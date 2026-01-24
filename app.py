# app.py (Modified)
import uuid
import datetime
import os
import io
import json
import pathlib
from typing import Dict, List, Literal, Optional, Any

from fastapi import FastAPI, Request, HTTPException, status, Depends, UploadFile, File
from fastapi.responses import HTMLResponse, FileResponse, Response, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
import PyPDF2
import re
import fitz  # PyMuPDF for better text extraction
from typing import Union

from pydantic import BaseModel, Field, validator

# ReportLab
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

# SQLAlchemy
from sqlalchemy import create_engine, Column, Integer, String, Float, Text, DateTime, func
from sqlalchemy.orm import sessionmaker, declarative_base, Session
from sqlalchemy.exc import IntegrityError

# Security
import bcrypt
import traceback
import httpx

from fastapi.encoders import jsonable_encoder # <--- Added for better 422 error handling

# --- Configuration (use environment variables in production) ---
TOGETHER_API_KEY = os.environ.get("TOGETHER_API_KEY", "3083cecd14ec71f9d9809009877296bed81785b5a656d43afb7a0eacb7607abc")
TOGETHER_MODEL_ID = "mistralai/Mixtral-8x7B-Instruct-v0.1"
TOGETHER_API_URL = "https://api.together.xyz/v1/chat/completions"

SQLALCHEMY_DATABASE_URL = os.environ.get("DATABASE_URL", "mysql+mysqlconnector://root:21102005@localhost/pcosdb")

# --- Database setup ---
# NOTE: Using a placeholder connection string. Replace with your actual DB URL if deploying.
engine = create_engine(SQLALCHEMY_DATABASE_URL, future=True) 
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class DBUser(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    email = Column(String(100), unique=True, index=True, nullable=False)
    password = Column(String(255), nullable=False)
    createdAt = Column(DateTime, default=func.now())


class DBRecord(Base):
    __tablename__ = "records"
    id = Column(Integer, primary_key=True, index=True)
    userId = Column(Integer, index=True)
    age = Column(Integer)
    bmi = Column(Float)
    cycleLength = Column(Integer)
    waistCm = Column(Float)
    symptoms = Column(Text)
    notes = Column(Text)
    createdAt = Column(DateTime, default=func.now())


Base.metadata.create_all(bind=engine)


def get_db():
    db: Session = SessionLocal()
    try:
        yield db
    finally:
        db.close()


# --- FastAPI init and models ---
app = FastAPI(title="MedTech Innovation Backend")

jwt_tokens: Dict[str, Dict[str, Any]] = {}


class User(BaseModel):
    email: str
    password: str


# START OF PATIENT DATA INPUT MODEL
class PatientData(BaseModel):
    age: int = Field(..., ge=12, le=100, description="Age of the patient in years.")
    
    # Changed last_menstrual_period to Optional
    last_menstrual_period: Optional[datetime.date] = Field(None, description="Date of the last menstrual period (YYYY-MM-DD).")

    @validator("last_menstrual_period")
    def validate_lmp(cls, v):
        if v and v > datetime.date.today():
            raise ValueError("Last menstrual period date cannot be in the future.")
        return v

    cycle_regularity: Literal["regular", "irregular", "absent"] = Field(..., description="Menstrual cycle regularity.")
    
    # Changed cycle_length to Optional[int] and relaxed the upper bound slightly
    cycle_length: Optional[int] = Field(None, ge=20, le=120, description="Typical menstrual cycle length in days (20-120).")
    
    @validator('cycle_length')
    def validate_cycle_length(cls, v, values):
        regularity = values.get('cycle_regularity')
        if regularity == "regular" and (v is None or not 20 <= v <= 35):
            raise ValueError("Regular cycle must have a length specified between 20 and 35 days.")
        if regularity in ["irregular", "absent"] and v is not None and v <= 35:
            raise ValueError("Cycle length for irregular/absent cycle is typically not a short, fixed number.")
        return v

    symptoms: List[
        Literal[
            "acne",
            "weight gain",
            "mood swings",
            "bloating",
            "hair loss",
            "excess facial/body hair (hirsutism)",
            "pelvic pain",
            "difficulty conceiving",
        ]
    ] = Field(..., description="List of self-reported symptoms. Note: 'breast tenderness', 'fatigue', and 'body cramps' are excluded as they are not standard PCOS indicators used by the AI model.")
    
    # Added a new key symptom for insulin resistance indicator
    acanthosis_nigricans: bool = Field(False, description="Presence of dark, velvety patches of skin (acanthosis nigricans).")

    bmi: float = Field(..., ge=15.0, le=60.0, description="Body Mass Index (BMI) in kg/m^2.")
    waist_size: float = Field(..., ge=30.0, le=200.0, description="Waist circumference in centimeters (cm).")

# END OF PATIENT DATA INPUT MODEL


class AuthResponse(BaseModel):
    token: str
    user_id: str
    role: str


class RiskAssessmentResponse(BaseModel):
    risk_level: Literal["Low", "Medium", "High"]
    probability_percent: float
    insights: List[str]


class ChatMessage(BaseModel):
    message: str


# --- Exception handlers ---
@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(status_code=422, content={"error": "Validation failed", "details": json.loads(jsonable_encoder(exc.errors()))}) # Corrected use of jsonable_encoder


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    print("--- 500 Internal Server Error ---")
    traceback.print_exc()
    print("---------------------------------")
    return JSONResponse(
        status_code=500,
        content={"error": "Internal server error", "details": "An unexpected error occurred. See server logs for details."},
    )


# --- JWT Helpers ---
def create_jwt_token(user_id: str, role: str) -> str:
    token = str(uuid.uuid4())
    jwt_tokens[token] = {"user_id": str(user_id), "role": role, "created_at": datetime.datetime.utcnow().isoformat()}
    return token


def get_current_user(token: str) -> Optional[Dict]:
    return jwt_tokens.get(token)


def get_auth_token(request: Request) -> str:
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Authorization token missing or invalid")
    return auth_header[7:]


def authenticate_user(request: Request) -> Dict:
    token = get_auth_token(request)
    user = get_current_user(token)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid token")
    return user


# --- AI risk simulation (UPDATED LOGIC) ---
RISK_PROFILES = {
    "High": (
        92.0, # Increased probability for High
        [
            "Your symptom profile indicates a high risk. It is crucial to consult a doctor.",
            "Immediate consultation with a specialist (endocrinologist/gynecologist) is strongly recommended.",
            "Focus on high-fiber, low glycemic index foods to manage insulin levels.",
        ],
    ),
    "Medium": (
        55.0, # Increased probability for Medium
        [
            "Your symptoms suggest a medium risk. Lifestyle changes can have a significant impact.",
            "Track your cycle and symptoms for a more accurate long-term view.",
            "Incorporate stress-reducing activities like yoga or meditation into your routine.",
            "Discuss testing for insulin resistance with your physician.",
        ],
    ),
    "Low": (
        15.0, # Increased probability for Low
        [
            "Your current profile indicates a low risk. Continue to monitor your health.",
            "Maintain a healthy diet and exercise regimen.",
            "Keep a record of your menstrual cycle and any changes in your body.",
        ],
    ),
}

def ai_risk_generator(patient_data: PatientData) -> RiskAssessmentResponse:
    # Score for PCOD/PCOS risk
    risk_score = 0
    symptoms_list = patient_data.symptoms
    
    # 1. Menstrual Irregularity (Key Criterion)
    if patient_data.cycle_regularity in ["irregular", "absent"]:
        risk_score += 4 # High weight for a primary diagnostic criterion
        
    # 2. Hyperandrogenism (Hirsutism/Acne/Hair Loss) (Key Criterion)
    hyperandrogen_symptoms = ["excess facial/body hair (hirsutism)", "acne", "hair loss"]
    if any(s in symptoms_list for s in hyperandrogen_symptoms):
        risk_score += 3
    
    # 3. Metabolic/Weight Factors
    if patient_data.bmi > 30.0:
        risk_score += 2 # Obesity
        
    elif patient_data.bmi > 25.0:
        risk_score += 1 # Overweight
        
    # Central obesity (Waist size cutoff is often 88cm for women)
    if patient_data.waist_size > 88.0:
        risk_score += 1
        
    # 4. Insulin Resistance Marker
    if patient_data.acanthosis_nigricans:
        risk_score += 2
        
    # 5. Other Symptoms
    if len(symptoms_list) >= 3:
        risk_score += 1
        
    # Determine Risk Level based on Score
    if risk_score >= 7:
        risk_level = "High"
    elif risk_score >= 4:
        risk_level = "Medium"
    else:
        risk_level = "Low"

    prob, base_insights = RISK_PROFILES[risk_level]
    insights = list(base_insights)

    # Add dynamic insights based on specific data
    if patient_data.cycle_regularity == "absent":
        insights.append("Menstrual cycle is absent (amenorrhea), which is a significant indicator requiring medical attention.")
    elif patient_data.cycle_regularity == "irregular":
        insights.append("An irregular menstrual cycle is a primary indicator often associated with PCOS/PCOD.")

    if patient_data.bmi > 25:
        insights.append(f"Your BMI ({patient_data.bmi:.1f}) is elevated; weight management is a key factor in managing hormonal balance.")
        
    if patient_data.acanthosis_nigricans:
         insights.append("The presence of Acanthosis Nigricans strongly suggests underlying insulin resistance. Diet and exercise are critical.")
         
    if "excess facial/body hair (hirsutism)" in symptoms_list:
        insights.append("Excessive hair growth (hirsutism) is a common sign of elevated androgen levels.")

    return RiskAssessmentResponse(risk_level=risk_level, probability_percent=prob, insights=insights)


# --- In-memory caches ---
patient_risk_cache: Dict[str, str] = {}
last_patient_data: Dict[str, PatientData] = {}
last_assessment_data: Dict[str, RiskAssessmentResponse] = {}


# --- Together AI LLM (async) ---
async def together_ai_consultant(query: str, risk_level: str, patient_data: PatientData) -> str:
    system_prompt = (
        f"You are a compassionate, non-diagnostic AI health consultant named OvaVista. "
        f"Your role is to offer general lifestyle advice (diet, yoga, meditation) based on the user's risk profile. "
        f"The user's current PCOD/PCOS risk level is **{risk_level}**. "
        f"Their symptoms include: {', '.join(patient_data.symptoms) if patient_data.symptoms else 'none'}. "
        f"Other data: Age: {patient_data.age}, BMI: {patient_data.bmi:.1f}, Cycle: {patient_data.cycle_regularity}. "
        f"Do NOT provide a diagnosis or medical advice. Always recommend consulting a doctor for definitive treatment. "
        f"Keep the response brief and encouraging."
    )

    payload = {
        "model": TOGETHER_MODEL_ID,
        "messages": [{"role": "system", "content": system_prompt}, {"role": "user", "content": query}],
        "temperature": 0.5,
        "max_tokens": 512,
        "stream": False,
    }

    # If the API key or endpoint is not properly configured, return a friendly error message.
    if not TOGETHER_API_KEY:
        return "AI consultant is not configured. Please set TOGETHER_API_KEY in environment."

    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                TOGETHER_API_URL,
                headers={"Authorization": f"Bearer {TOGETHER_API_KEY}", "Content-Type": "application/json"},
                json=payload,
                timeout=30.0,
            )
            response.raise_for_status()
            data = response.json()
            if data and "choices" in data and data["choices"]:
                return data["choices"][0]["message"]["content"].strip()
            return "Sorry, I received an empty response from the AI model."
    except httpx.HTTPStatusError as e:
        print(f"HTTP Error: {e.response.status_code} - {e.response.text}")
        return f"An error occurred with the AI service. Status code: {e.response.status_code}."
    except Exception as e:
        print("General Error in AI consultant:", e)
        traceback.print_exc()
        return "An unexpected error occurred while contacting the AI consultant."


# --- Auth endpoints ---
@app.post("/api/signup", response_model=AuthResponse)
def signup(user: User, db: Session = Depends(get_db)):
    """Secure signup endpoint (using MySQL DB). All signups are 'patient' role by default."""
    user_role = "patient"
    hashed_password = bcrypt.hashpw(user.password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")
    new_user = DBUser(email=user.email, password=hashed_password)

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="User already exists")
    except Exception:
        db.rollback()
        traceback.print_exc()
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Could not create user")
    # success:
    user_id_str = str(new_user.id)
    token = create_jwt_token(user_id_str, user_role)
    return AuthResponse(token=token, user_id=user_id_str, role=user_role)


@app.post("/api/login", response_model=AuthResponse)
def login(user: User, db: Session = Depends(get_db)):
    db_user = db.query(DBUser).filter(DBUser.email == user.email).first()
    if not db_user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")

    if bcrypt.checkpw(user.password.encode("utf-8"), db_user.password.encode("utf-8")):
        user_id_str = str(db_user.id)
        role = "patient"
        token = create_jwt_token(user_id_str, role)
        return AuthResponse(token=token, user_id=user_id_str, role=role)

    raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")


# --- Patient data submission ---
@app.post("/api/patient/data", response_model=RiskAssessmentResponse)
def submit_patient_data(patient_data: PatientData, user: Dict = Depends(authenticate_user), db: Session = Depends(get_db)):
    user_id = int(user["user_id"])
    user_id_str = user["user_id"]
    try:
        assessment = ai_risk_generator(patient_data)

        # store in-memory for quick access
        last_patient_data[user_id_str] = patient_data
        last_assessment_data[user_id_str] = assessment
        patient_risk_cache[user_id_str] = assessment.risk_level

        # Save to DB (store symptoms as JSON string)
        new_record = DBRecord(
            userId=user_id,
            age=patient_data.age,
            bmi=patient_data.bmi,
            # Use 0 if cycle_length is None to satisfy the DB schema (which is INTEGER)
            cycleLength=patient_data.cycle_length if patient_data.cycle_length is not None else 0, 
            waistCm=patient_data.waist_size,
            # Added acanthosis_nigricans to the symptoms stored in DB
            symptoms=json.dumps(patient_data.symptoms + ([ "acanthosis_nigricans"] if patient_data.acanthosis_nigricans else [])), 
            notes=f"Risk: {assessment.risk_level}, Prob: {assessment.probability_percent:.1f}%",
        )
        db.add(new_record)
        db.commit()
        return assessment
    except Exception as e:
        if db:
            db.rollback()
        print(f"Exception during submit_patient_data for user {user_id_str}: {e}")
        traceback.print_exc()
        # The 500 detail will now include the actual error message
        raise HTTPException(status_code=500, detail=f"Server error: {str(e)}. Check server logs for full traceback.")


# --- Enhanced PDF generation with exercise details and visual design ---
def create_pcos_report(patient_data: PatientData, assessment: RiskAssessmentResponse, user_id_str: str) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    
    Story = []
    Story.append(Paragraph("<b>OvaVista PCOS Health Report</b>", styles["Title"]))
    Story.append(Paragraph(f"Generated: {datetime.date.today().strftime('%B %d, %Y')}", styles["Normal"]))
    Story.append(Paragraph(f"Patient ID: {user_id_str}", styles["Normal"]))
    Story.append(Spacer(1, 36))
    
    # Risk Assessment
    Story.append(Paragraph(f"<b>Risk Level: {assessment.risk_level}</b>", styles["Heading2"]))
    Story.append(Paragraph(f"Probability: {assessment.probability_percent:.1f}%", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Health Summary
    Story.append(Paragraph("<b>Health Summary:</b>", styles["Heading2"]))
    Story.append(Paragraph(f"Age: {patient_data.age} years", styles["Normal"]))
    Story.append(Paragraph(f"BMI: {patient_data.bmi:.1f}", styles["Normal"]))
    Story.append(Paragraph(f"Cycle: {patient_data.cycle_regularity}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # AI Insights
    Story.append(Paragraph("<b>AI Insights:</b>", styles["Heading2"]))
    for insight in assessment.insights:
        Story.append(Paragraph(f"• {insight}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Exercise Recommendations
    Story.append(Paragraph("<b>Exercise Recommendations:</b>", styles["Heading2"]))
    if patient_data.bmi > 25:
        Story.append(Paragraph("• Weight Management Cardio (30-40 min, 5x/week)", styles["Normal"]))
        Story.append(Paragraph("  Video: https://www.youtube.com/watch?v=YukpAFgNJM8", styles["Normal"]))
    else:
        Story.append(Paragraph("• Maintenance Cardio (20-30 min, 4x/week)", styles["Normal"]))
        Story.append(Paragraph("  Video: https://www.youtube.com/watch?v=0ykIa18M9sM", styles["Normal"]))
    
    if 'mood swings' in patient_data.symptoms:
        Story.append(Paragraph("• Stress-Relief Yoga (20-30 min, daily)", styles["Normal"]))
        Story.append(Paragraph("  Video: https://www.youtube.com/watch?v=5JvbjrLESPs", styles["Normal"]))
    
    if patient_data.acanthosis_nigricans:
        Story.append(Paragraph("• Insulin Resistance Training (30-40 min, 3x/week)", styles["Normal"]))
        Story.append(Paragraph("  Video: https://www.youtube.com/watch?v=05M4N--J3Zg", styles["Normal"]))
    
    Story.append(Spacer(1, 24))
    
    # Medication Reminders
    Story.append(Paragraph("<b>Medication Reminders:</b>", styles["Heading2"]))
    if patient_data.bmi > 30:
        Story.append(Paragraph("• Metformin: 500mg twice daily with meals", styles["Normal"]))
    if patient_data.cycle_regularity in ['irregular', 'absent']:
        Story.append(Paragraph("• Birth Control Pills: Daily at same time", styles["Normal"]))
    Story.append(Paragraph("• Use Medisafe app for medication tracking", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Nutrition Plan
    Story.append(Paragraph("<b>Nutrition Guidelines:</b>", styles["Heading2"]))
    Story.append(Paragraph("• Breakfast: Greek yogurt with berries", styles["Normal"]))
    Story.append(Paragraph("• Lunch: Quinoa salad with lean protein", styles["Normal"]))
    Story.append(Paragraph("• Dinner: Grilled fish with vegetables", styles["Normal"]))
    Story.append(Paragraph("• Supplements: Inositol 2g twice daily", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Follow-up
    Story.append(Paragraph("<b>Follow-up Schedule:</b>", styles["Heading2"]))
    Story.append(Paragraph("• 2 weeks: Review lifestyle changes", styles["Normal"]))
    Story.append(Paragraph("• 1 month: Assess progress", styles["Normal"]))
    Story.append(Paragraph("• 3 months: Hormone panel testing", styles["Normal"]))
    Story.append(Spacer(1, 36))
    
    # Disclaimer
    Story.append(Paragraph("<b>Disclaimer:</b> This AI-generated report is for educational purposes only. Consult healthcare professionals for medical advice.", styles["Normal"]))
    
    doc.build(Story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes
    from reportlab.lib.colors import HexColor, Color
    from reportlab.platypus import Table, TableStyle, Image, PageBreak
    from reportlab.lib.units import inch
    from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
    from reportlab.graphics.shapes import Drawing, Rect
    from reportlab.graphics import renderPDF
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, leftMargin=50, rightMargin=50, topMargin=60, bottomMargin=60)
    styles = getSampleStyleSheet()
    
    # --- FIX START ---
    # Set the base font to Helvetica for maximum compatibility in all environments,
    # resolving potential errors with ReportLab not finding font files (e.g., Times-Roman).
    styles['Normal'].fontName = 'Helvetica'
    styles['Normal'].fontSize = 10
    # --- FIX END ---
    
    # Custom styles
    styles.add(ParagraphStyle(name='CustomTitle', parent=styles['Title'], fontSize=24, textColor=HexColor('#6366f1'), alignment=TA_CENTER, spaceAfter=20))
    styles.add(ParagraphStyle(name='SectionHeader', parent=styles['Heading1'], fontSize=16, textColor=HexColor('#8b5cf6'), spaceAfter=12, spaceBefore=20))
    styles.add(ParagraphStyle(name='SubHeader', parent=styles['Heading2'], fontSize=14, textColor=HexColor('#ec4899'), spaceAfter=8))
    # Using 'Helvetica' explicitly for BodyText for consistency and reliability
    styles.add(ParagraphStyle(name='BodyText', parent=styles['Normal'], fontSize=11, leading=14, alignment=TA_JUSTIFY, fontName='Helvetica'))
    styles.add(ParagraphStyle(name='ExerciseTitle', parent=styles['Normal'], fontSize=12, textColor=HexColor('#059669'), fontName='Helvetica-Bold'))
    styles.add(ParagraphStyle(name='Watermark', parent=styles['Normal'], fontSize=40, textColor=HexColor('#f3f4f6'), alignment=TA_CENTER, fontName='Helvetica-Bold'))
    
    def add_watermark(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(HexColor('#f8fafc'))
        canvas.setFont('Helvetica-Bold', 50)
        canvas.rotate(45)
        canvas.drawCentredText(400, -100, 'OvaVista')
        canvas.restoreState()
    
    Story = []
    
    try: # <--- Added try-except block for detailed PDF generation debugging
        # Page 1: Cover & Summary
        Story.append(Paragraph('🌸 OvaVista Health Report 🌸', styles['CustomTitle']))
        Story.append(Paragraph(f'PCOS Risk Assessment & Wellness Plan', styles['SubHeader']))
        Story.append(Spacer(1, 0.3 * inch))
        
        # Patient Info Table
        patient_info = [
            ['Report Date:', datetime.date.today().strftime('%B %d, %Y')],
            ['Patient ID:', user_id_str],
            ['Age:', f'{patient_data.age} years'],
            ['BMI:', f'{patient_data.bmi:.1f}'],
            ['Assessment Type:', 'AI-Powered PCOS Risk Analysis']
        ]
        
        info_table = Table(patient_info, colWidths=[2*inch, 3*inch])
        info_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), HexColor('#f8fafc')),
            ('TEXTCOLOR', (0, 0), (0, -1), HexColor('#6366f1')),
            ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 11),
            ('GRID', (0, 0), (-1, -1), 1, HexColor('#e2e8f0')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 12),
            ('RIGHTPADDING', (0, 0), (-1, -1), 12),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8)
        ]))
        Story.append(info_table)
        Story.append(Spacer(1, 0.4 * inch))
        
        # Risk Assessment Box
        risk_color = '#10b981' if assessment.risk_level == 'Low' else '#f59e0b' if assessment.risk_level == 'Medium' else '#ef4444'
        Story.append(Paragraph('🎯 Risk Assessment Result', styles['SectionHeader']))
        
        risk_data = [[
            f'Risk Level: {assessment.risk_level.upper()}',
            f'Probability: {assessment.probability_percent:.1f}%'
        ]]
        
        risk_table = Table(risk_data, colWidths=[3*inch, 2*inch])
        risk_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, -1), HexColor(risk_color)),
            ('TEXTCOLOR', (0, 0), (-1, -1), HexColor('#ffffff')),
            ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 14),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 15),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 15)
        ]))
        Story.append(risk_table)
        Story.append(PageBreak())
        
        # Page 2: Detailed Health Metrics
        Story.append(Paragraph('📊 Detailed Health Analysis', styles['SectionHeader']))
        
        all_symptoms = list(patient_data.symptoms)
        if patient_data.acanthosis_nigricans:
            all_symptoms.append("Acanthosis Nigricans")
        
        cycle_length_text = f"{patient_data.cycle_length} days" if patient_data.cycle_length else "Irregular/Absent"
        
        health_metrics = [
            ['Metric', 'Value', 'Status'],
            ['Body Mass Index', f'{patient_data.bmi:.1f}', 'Normal' if 18.5 <= patient_data.bmi <= 24.9 else 'Attention Needed'],
            ['Waist Circumference', f'{patient_data.waist_size} cm', 'Normal' if patient_data.waist_size < 80 else 'Monitor'],
            ['Cycle Regularity', patient_data.cycle_regularity.title(), 'Regular' if patient_data.cycle_regularity == 'regular' else 'Irregular'],
            ['Average Cycle Length', cycle_length_text, 'Normal' if patient_data.cycle_length and 21 <= patient_data.cycle_length <= 35 else 'Variable'],
            ['Reported Symptoms', f'{len(all_symptoms)} symptoms', 'Low' if len(all_symptoms) <= 2 else 'Multiple']
        ]
        
        metrics_table = Table(health_metrics, colWidths=[2.5*inch, 1.5*inch, 1.5*inch])
        metrics_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), HexColor('#6366f1')),
            ('TEXTCOLOR', (0, 0), (-1, 0), HexColor('#ffffff')),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 1, HexColor('#e2e8f0')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('LEFTPADDING', (0, 0), (-1, -1), 8),
            ('RIGHTPADDING', (0, 0), (-1, -1), 8),
            ('TOPPADDING', (0, 0), (-1, -1), 6),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 6),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [HexColor('#f8fafc'), HexColor('#ffffff')])
        ]))
        Story.append(metrics_table)
        Story.append(Spacer(1, 0.3 * inch))
        
        # AI Insights
        Story.append(Paragraph('🤖 AI-Generated Insights', styles['SectionHeader']))
        for i, insight in enumerate(assessment.insights, 1):
            Story.append(Paragraph(f'{i}. {insight}', styles['BodyText']))
            Story.append(Spacer(1, 0.1 * inch))
        
        Story.append(PageBreak())
        
        # Page 3: Exercise & Yoga Recommendations
        Story.append(Paragraph('🧘‍♀️ Personalized Exercise & Yoga Plan', styles['SectionHeader']))
        
        exercises = [
            {
                'name': 'PCOS-Friendly Cardio Workout',
                'duration': '20-30 minutes',
                'frequency': '4-5 times per week',
                'description': 'Low-impact cardio exercises including brisk walking, swimming, or cycling to improve insulin sensitivity.',
                'youtube': 'https://youtube.com/watch?v=dQw4w9WgXcQ',
                'benefits': 'Improves insulin sensitivity, aids weight management, reduces inflammation'
            },
            {
                'name': 'Yoga for Hormonal Balance',
                'duration': '15-25 minutes',
                'frequency': 'Daily',
                'description': 'Gentle yoga poses including Child\'s Pose, Cat-Cow, and Butterfly Pose to reduce stress and balance hormones.',
                'youtube': 'https://youtube.com/watch?v=yoga_pcos_123',
                'benefits': 'Reduces cortisol levels, improves flexibility, promotes relaxation'
            },
            {
                'name': 'Strength Training Circuit',
                'duration': '25-35 minutes',
                'frequency': '2-3 times per week',
                'description': 'Bodyweight exercises including squats, lunges, push-ups, and planks to build lean muscle mass.',
                'youtube': 'https://youtube.com/watch?v=strength_pcos_456',
                'benefits': 'Increases metabolism, improves insulin sensitivity, builds lean muscle'
            }
        ]
        
        # AI-generated exercises - simplified format
        exercises = []
        if patient_data.bmi > 25:
            exercises.append('PCOS Weight Management Cardio (25-35 min, 5-6x/week): Moderate cardio for fat burning. Video: https://youtube.com/watch?v=pcos-cardio-weight')
        else:
            exercises.append('PCOS Maintenance Cardio (20-25 min, 4-5x/week): Light cardio for hormonal balance. Video: https://youtube.com/watch?v=pcos-cardio-maintain')
        
        if 'mood swings' in patient_data.symptoms or assessment.risk_level == 'High':
            exercises.append('Stress-Relief Yoga (20-30 min, Daily): Restorative poses for stress reduction. Video: https://youtube.com/watch?v=pcos-stress-yoga')
        else:
            exercises.append('Hormonal Balance Yoga (15-20 min, Daily): Dynamic flow for ovarian health. Video: https://youtube.com/watch?v=pcos-hormone-yoga')
        
        if patient_data.acanthosis_nigricans or patient_data.waist_size > 88:
            exercises.append('Insulin Resistance Strength (30-40 min, 3-4x/week): High-intensity resistance training. Video: https://youtube.com/watch?v=pcos-strength-insulin')
        
        for i, exercise in enumerate(exercises, 1):
            Story.append(Paragraph(f'<b>Exercise {i}:</b> {exercise}', styles['BodyText']))
            Story.append(Spacer(1, 0.1 * inch))
        
        Story.append(PageBreak())
        
        # Page 4: Nutrition & Lifestyle
        Story.append(Paragraph('🥗 Nutrition & Lifestyle Recommendations', styles['SectionHeader']))
        
        nutrition_tips = [
            'Focus on low glycemic index foods to manage insulin levels',
            'Include anti-inflammatory foods like fatty fish, leafy greens, and berries',
            'Limit processed foods and refined sugars',
            'Stay hydrated with 8-10 glasses of water daily',
            'Consider omega-3 supplements after consulting your healthcare provider'
        ]
        
        Story.append(Paragraph('🍎 Dietary Guidelines:', styles['SubHeader']))
        for tip in nutrition_tips:
            Story.append(Paragraph(f'• {tip}', styles['BodyText']))
            Story.append(Spacer(1, 0.05 * inch))
        
        Story.append(Spacer(1, 0.2 * inch))
        
        lifestyle_tips = [
            'Maintain a consistent sleep schedule (7-9 hours nightly)',
            'Practice stress management techniques like meditation or deep breathing',
            'Track your menstrual cycle and symptoms',
            'Schedule regular check-ups with your healthcare provider',
            'Join PCOS support groups for emotional support'
        ]
        
        Story.append(Paragraph('🌟 Lifestyle Modifications:', styles['SubHeader']))
        for tip in lifestyle_tips:
            Story.append(Paragraph(f'• {tip}', styles['BodyText']))
            Story.append(Spacer(1, 0.05 * inch))
        
        Story.append(PageBreak())
        
        # Page 5: Medicine Reminders & Follow-up
        Story.append(Paragraph('💊 Medication Management & Follow-up', styles['SectionHeader']))
        
        Story.append(Paragraph('💊 AI-Recommended Medication Reminders:', styles['SubHeader']))
        
        # AI-generated medication recommendations - simplified
        medications = []
        
        if patient_data.acanthosis_nigricans or patient_data.bmi > 30:
            medications.append('Metformin: Insulin sensitivity - Twice daily with meals (Take with food)')
        
        if patient_data.cycle_regularity in ['irregular', 'absent']:
            medications.append('Birth Control Pills: Cycle regulation - Daily at same time (Set alarm)')
        
        if any(s in patient_data.symptoms for s in ['acne', 'excess facial/body hair (hirsutism)', 'hair loss']):
            medications.append('Spironolactone: Androgen blocker - Once daily morning (Monitor potassium)')
        
        medications.append('Inositol Supplement: Natural insulin sensitizer - Twice daily with meals')
        
        if assessment.risk_level == 'High':
            medications.append('Omega-3 Fish Oil: Anti-inflammatory - Once daily with meal')
        
        Story.append(Paragraph('<b>Recommended Medications (Consult doctor first):</b>', styles['BodyText']))
        for med in medications:
            Story.append(Paragraph(f'• {med}', styles['BodyText']))
            Story.append(Spacer(1, 0.05 * inch))
        
        Story.append(Spacer(1, 0.1 * inch))
        Story.append(Paragraph('<b>Digital Reminder:</b> Use apps like "Medisafe" for medication tracking.', styles['BodyText']))
        Story.append(Spacer(1, 0.3 * inch))
        
        # Follow-up schedule
        Story.append(Paragraph('📅 Recommended Follow-up Schedule:', styles['SubHeader']))
        followup_items = [
            '2 weeks: Review lifestyle changes and initial symptoms',
            '1 month: Assess exercise routine and dietary modifications',
            '3 months: Comprehensive health check and hormone levels',
            '6 months: Long-term progress evaluation and plan adjustment'
        ]
        
        for item in followup_items:
            Story.append(Paragraph(f'• {item}', styles['BodyText']))
            Story.append(Spacer(1, 0.05 * inch))
        
        Story.append(Spacer(1, 0.3 * inch))
        
        # Disclaimer
        Story.append(Paragraph('⚠️ Important Disclaimer', styles['SubHeader']))
        Story.append(Paragraph(
            'This report is generated by AI based on the information provided and is for educational purposes only. '
            'It is NOT a medical diagnosis or substitute for professional medical advice. Always consult qualified '
            'healthcare professionals for diagnosis, treatment, and medical decisions. The exercise and nutrition '
            'recommendations should be discussed with your healthcare provider before implementation.',
            styles['BodyText']
        ))
        
        # Footer
        Story.append(Spacer(1, 0.2 * inch))
        Story.append(Paragraph('Generated by OvaVista AI Health Platform | www.ovavista.com', 
                              ParagraphStyle('Footer', parent=styles['Normal'], fontSize=8, 
                                           textColor=HexColor('#9ca3af'), alignment=TA_CENTER, fontName='Helvetica')))
        
        doc.build(Story, onFirstPage=add_watermark, onLaterPages=add_watermark)
        pdf_bytes = buffer.getvalue()
        buffer.close()
        return pdf_bytes
        
    except Exception as e:
        # If an error still occurs, print the specific failure point
        print(f"CRITICAL: Reportlab generation failed inside create_pcos_report: {e}")
        traceback.print_exc()
        # Re-raise the exception after logging details
        raise
        
@app.post("/api/report/pdf")
def download_pdf_report(user: Dict = Depends(authenticate_user)):
    user_id_str = user["user_id"]
    patient_data = last_patient_data.get(user_id_str)
    assessment = last_assessment_data.get(user_id_str)

    if not patient_data or not assessment:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No recent assessment data found to generate report.")

    try:
        pdf_content = create_pcos_report(patient_data, assessment, user_id_str)
    except Exception as e:
        # Updated detail to include the specific error type from ReportLab failure
        error_detail = f"Failed to generate PDF report due to internal rendering error: {type(e).__name__}"
        print(f"Reportlab PDF Generation Error caught in endpoint: {e}")
        # The internal function now re-raises, so we catch it here and convert to HTTP error
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=error_detail)

    return Response(
        content=pdf_content,
        media_type="application/pdf",
        headers={"Content-Disposition": f"attachment; filename=OvaVista_Report_{datetime.date.today().strftime('%Y%m%d')}.pdf"},
    )


# --- PDF Lab Data Upload endpoint ---
@app.post("/api/lab-data/upload")
async def upload_lab_pdf(file: UploadFile = File(...), user: Dict = Depends(authenticate_user)):
    if not file.filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    
    try:
        content = await file.read()
        
        # Enhanced text extraction
        text = extract_text_from_pdf(content)
        
        if not text.strip():
            return {"success": False, "message": "Could not extract text from PDF. The file might be image-based or corrupted."}
        
        # Extract lab values with enhanced patterns
        lab_data = extract_lab_values(text)
        
        # Provide detailed feedback
        if lab_data:
            message = f"PDF processed successfully. Extracted {len(lab_data)} lab values."
        else:
            message = "PDF processed but no recognizable lab values found. Please ensure the PDF contains standard lab report format."
        
        return {
            "success": True, 
            "extracted_data": lab_data, 
            "message": message,
            "raw_text_preview": text[:500] + "..." if len(text) > 500 else text  # For debugging
        }
    
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error processing PDF: {str(e)}")

def extract_text_from_pdf(content: bytes) -> str:
    """Extract text using multiple methods for maximum compatibility"""
    text = ""
    
    # Method 1: Try PyMuPDF (fitz) - better for complex PDFs
    try:
        doc = fitz.open(stream=content, filetype="pdf")
        for page in doc:
            text += page.get_text() + "\n"
        doc.close()
        if text.strip():
            return text
    except Exception as e:
        print(f"PyMuPDF extraction failed: {e}")
    
    # Method 2: Fallback to PyPDF2
    try:
        pdf_reader = PyPDF2.PdfReader(io.BytesIO(content))
        for page in pdf_reader.pages:
            text += page.extract_text() + "\n"
        if text.strip():
            return text
    except Exception as e:
        print(f"PyPDF2 extraction failed: {e}")
    
    return text

def extract_lab_values(text: str) -> dict:
    """Enhanced lab value extraction with multiple pattern matching"""
    lab_data = {}
    text_lower = text.lower()
    
    # Comprehensive patterns for each lab value
    patterns = {
        'testosterone': [
            r'testosterone[:\s]*([0-9]+\.?[0-9]*)',
            r'test[osterone]*[:\s]*([0-9]+\.?[0-9]*)',
            r't[\s]*[:\s]*([0-9]+\.?[0-9]*)\s*ng/dl',
            r'total\s*testosterone[:\s]*([0-9]+\.?[0-9]*)',
            r'serum\s*testosterone[:\s]*([0-9]+\.?[0-9]*)',
        ],
        'fsh': [
            r'fsh[:\s]*([0-9]+\.?[0-9]*)',
            r'follicle\s*stimulating\s*hormone[:\s]*([0-9]+\.?[0-9]*)',
            r'f\.?s\.?h\.?[:\s]*([0-9]+\.?[0-9]*)',
        ],
        'lh': [
            r'lh[:\s]*([0-9]+\.?[0-9]*)',
            r'luteinizing\s*hormone[:\s]*([0-9]+\.?[0-9]*)',
            r'l\.?h\.?[:\s]*([0-9]+\.?[0-9]*)',
        ],
        'insulin': [
            r'insulin[:\s]*([0-9]+\.?[0-9]*)',
            r'fasting\s*insulin[:\s]*([0-9]+\.?[0-9]*)',
            r'serum\s*insulin[:\s]*([0-9]+\.?[0-9]*)',
            r'ins[:\s]*([0-9]+\.?[0-9]*)\s*μu/ml',
        ],
        'glucose': [
            r'glucose[:\s]*([0-9]+\.?[0-9]*)',
            r'fasting\s*glucose[:\s]*([0-9]+\.?[0-9]*)',
            r'blood\s*glucose[:\s]*([0-9]+\.?[0-9]*)',
            r'fbg[:\s]*([0-9]+\.?[0-9]*)',
            r'fbs[:\s]*([0-9]+\.?[0-9]*)',
        ],
        'cholesterol': [
            r'cholesterol[:\s]*([0-9]+\.?[0-9]*)',
            r'total\s*cholesterol[:\s]*([0-9]+\.?[0-9]*)',
            r'chol[:\s]*([0-9]+\.?[0-9]*)',
            r't\.?chol[:\s]*([0-9]+\.?[0-9]*)',
        ],
        'triglycerides': [
            r'triglycerides[:\s]*([0-9]+\.?[0-9]*)',
            r'tg[:\s]*([0-9]+\.?[0-9]*)',
            r'trigs[:\s]*([0-9]+\.?[0-9]*)',
        ],
        'vitamin_d': [
            r'vitamin\s*d[:\s]*([0-9]+\.?[0-9]*)',
            r'vit\s*d[:\s]*([0-9]+\.?[0-9]*)',
            r'25\s*oh\s*d[:\s]*([0-9]+\.?[0-9]*)',
            r'25\s*hydroxy\s*vitamin\s*d[:\s]*([0-9]+\.?[0-9]*)',
        ],
        'thyroid_tsh': [
            r'tsh[:\s]*([0-9]+\.?[0-9]*)',
            r'thyroid\s*stimulating\s*hormone[:\s]*([0-9]+\.?[0-9]*)',
            r't\.?s\.?h\.?[:\s]*([0-9]+\.?[0-9]*)',
        ],
    }
    
    # Additional patterns for common lab report formats
    additional_patterns = {
        'hemoglobin': r'h[ae]moglobin[:\s]*([0-9]+\.?[0-9]*)',
        'hba1c': r'hba1c[:\s]*([0-9]+\.?[0-9]*)',
        'creatinine': r'creatinine[:\s]*([0-9]+\.?[0-9]*)',
        'urea': r'urea[:\s]*([0-9]+\.?[0-9]*)',
        'hdl': r'hdl[:\s]*([0-9]+\.?[0-9]*)',
        'ldl': r'ldl[:\s]*([0-9]+\.?[0-9]*)',
    }
    
    # Combine all patterns
    all_patterns = {**patterns, **additional_patterns}
    
    # Extract values using multiple pattern attempts
    for key, pattern_list in all_patterns.items():
        if isinstance(pattern_list, str):
            pattern_list = [pattern_list]
        
        for pattern in pattern_list:
            matches = re.findall(pattern, text_lower, re.IGNORECASE)
            if matches:
                try:
                    # Take the first valid numeric match
                    value = float(matches[0])
                    # Validate reasonable ranges
                    if validate_lab_value(key, value):
                        lab_data[key] = value
                        break
                except (ValueError, IndexError):
                    continue
    
    # Try table-based extraction for structured data
    table_data = extract_from_table_format(text)
    lab_data.update(table_data)
    
    return lab_data

def validate_lab_value(key: str, value: float) -> bool:
    """Validate if extracted lab values are within reasonable ranges"""
    ranges = {
        'testosterone': (0, 200),
        'fsh': (0, 50),
        'lh': (0, 100),
        'insulin': (0, 100),
        'glucose': (50, 400),
        'cholesterol': (100, 500),
        'triglycerides': (30, 1000),
        'vitamin_d': (5, 150),
        'thyroid_tsh': (0.1, 20),
        'hemoglobin': (5, 20),
        'hba1c': (4, 15),
        'creatinine': (0.5, 5),
        'urea': (10, 100),
        'hdl': (20, 150),
        'ldl': (50, 300),
    }
    
    if key in ranges:
        min_val, max_val = ranges[key]
        return min_val <= value <= max_val
    return True

def extract_from_table_format(text: str) -> dict:
    """Extract data from table-like formats in PDFs"""
    lab_data = {}
    lines = text.split('\n')
    
    # Look for table patterns like "Test Name | Value | Range"
    for i, line in enumerate(lines):
        line = line.strip().lower()
        
        # Skip empty lines
        if not line:
            continue
        
        # Look for lines with test names and values
        if any(test in line for test in ['testosterone', 'fsh', 'lh', 'insulin', 'glucose', 'cholesterol']):
            # Try to extract number from the same line or next few lines
            for j in range(i, min(i + 3, len(lines))):
                numbers = re.findall(r'([0-9]+\.?[0-9]*)', lines[j])
                if numbers:
                    try:
                        value = float(numbers[0])
                        # Map line content to lab keys
                        if 'testosterone' in line:
                            lab_data['testosterone'] = value
                        elif 'fsh' in line:
                            lab_data['fsh'] = value
                        elif 'lh' in line:
                            lab_data['lh'] = value
                        elif 'insulin' in line:
                            lab_data['insulin'] = value
                        elif 'glucose' in line:
                            lab_data['glucose'] = value
                        elif 'cholesterol' in line:
                            lab_data['cholesterol'] = value
                        break
                    except ValueError:
                        continue
    
    return lab_data

# --- Chat endpoint using Together AI ---
@app.post("/api/chat")
async def chat_with_consultant(message: ChatMessage, user: Dict = Depends(authenticate_user)):
    user_id_str = user["user_id"]
    risk_level = patient_risk_cache.get(user_id_str, "Medium")
    patient_data = last_patient_data.get(user_id_str)

    if not patient_data:
        # default contextual mock (updated to match new schema)
        patient_data = PatientData(
            age=30,
            last_menstrual_period=datetime.date.today(),
            cycle_regularity="regular",
            cycle_length=28,
            symptoms=[],
            acanthosis_nigricans=False,
            bmi=22.0,
            waist_size=75.0,
        )

    response_text = await together_ai_consultant(message.message, risk_level, patient_data)
    return {"response": response_text}


# --- Serve frontend static files ---
BASE_DIR = pathlib.Path(__file__).parent.resolve()
STATIC_FILES_DIR = BASE_DIR / "src"
if STATIC_FILES_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_FILES_DIR), name="static")


@app.get("/", response_class=HTMLResponse)
async def serve_login():
    # Assuming login.html is in a 'src' directory relative to app.py
    file_path = pathlib.Path("src/login.html") 
    if not file_path.is_absolute():
        file_path = pathlib.Path(__file__).parent / file_path

    if file_path.exists():
        return FileResponse(str(file_path))
    return HTMLResponse("<h3>Login page not found (src/login.html)</h3>", status_code=404)


@app.get("/index.html", response_class=HTMLResponse)
async def serve_dashboard():
    # Assuming index.html is in a 'src' directory relative to app.py
    file_path = pathlib.Path("src/index.html")
    if not file_path.is_absolute():
        file_path = pathlib.Path(__file__).parent / file_path
        
    if file_path.exists():
        return FileResponse(str(file_path))
    return HTMLResponse("<h3>Index page not found (src/index.html)</h3>", status_code=404)


@app.get("/signup.html", response_class=HTMLResponse)
async def serve_signup():
    # Assuming signup.html is in a 'src' directory relative to app.py
    file_path = pathlib.Path("src/signup.html")
    if not file_path.is_absolute():
        file_path = pathlib.Path(__file__).parent / file_path
        
    if file_path.exists():
        return FileResponse(str(file_path))
    return HTMLResponse("<h3>Signup page not found (src/signup.html)</h3>", status_code=404)
