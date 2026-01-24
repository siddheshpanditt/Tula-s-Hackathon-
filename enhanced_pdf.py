# Enhanced PDF generation with comprehensive patient guidance
import io
import datetime
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer

def create_comprehensive_pcos_report(patient_data, assessment, user_id_str) -> bytes:
    """Generate a comprehensive PCOS assessment PDF report with detailed patient guidance."""
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, leftMargin=50, rightMargin=50, topMargin=60, bottomMargin=60)
    styles = getSampleStyleSheet()
    
    # Custom styles for better readability
    styles['Normal'].fontName = 'Helvetica'
    styles['Normal'].fontSize = 10
    
    Story = []
    
    # Title Page
    Story.append(Paragraph("<b>🌸 OvaVista PCOS Health Report 🌸</b>", styles["Title"]))
    Story.append(Paragraph("Your Complete Guide to Managing PCOS", styles["Heading2"]))
    Story.append(Spacer(1, 36))
    
    # Executive Summary
    Story.append(Paragraph("<b>Executive Summary</b>", styles["Heading2"]))
    summary_text = f"Based on your assessment, you have a <b>{assessment.risk_level}</b> risk level ({assessment.probability_percent:.1f}% probability) for PCOS. This comprehensive report provides personalized recommendations to help you manage your health effectively."
    Story.append(Paragraph(summary_text, styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Patient Information
    Story.append(Paragraph("<b>Your Health Profile</b>", styles["Heading2"]))
    Story.append(Paragraph(f"Report Date: {datetime.date.today().strftime('%B %d, %Y')}", styles["Normal"]))
    Story.append(Paragraph(f"Patient ID: {user_id_str}", styles["Normal"]))
    Story.append(Paragraph(f"Age: {patient_data.age} years", styles["Normal"]))
    
    # BMI category
    bmi_category = "Underweight" if patient_data.bmi < 18.5 else "Normal" if patient_data.bmi < 25 else "Overweight" if patient_data.bmi < 30 else "Obese"
    Story.append(Paragraph(f"BMI: {patient_data.bmi:.1f} kg/m² ({bmi_category})", styles["Normal"]))
    
    # Waist risk
    waist_risk = "High risk" if patient_data.waist_size > 88 else "Moderate risk" if patient_data.waist_size > 80 else "Low risk"
    Story.append(Paragraph(f"Waist Circumference: {patient_data.waist_size} cm ({waist_risk})", styles["Normal"]))
    
    Story.append(Paragraph(f"Cycle Regularity: {patient_data.cycle_regularity.title()}", styles["Normal"]))
    if patient_data.cycle_length:
        Story.append(Paragraph(f"Cycle Length: {patient_data.cycle_length} days", styles["Normal"]))
    if patient_data.last_menstrual_period:
        Story.append(Paragraph(f"Last Menstrual Period: {patient_data.last_menstrual_period.strftime('%B %d, %Y')}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Risk Assessment with detailed explanation
    Story.append(Paragraph("<b>Detailed Risk Assessment</b>", styles["Heading2"]))
    Story.append(Paragraph(f"Risk Level: <b>{assessment.risk_level}</b>", styles["Normal"]))
    Story.append(Paragraph(f"Probability: {assessment.probability_percent:.1f}%", styles["Normal"]))
    
    risk_explanations = {
        "High": "Your symptoms and health profile indicate a high likelihood of PCOS. Immediate medical consultation is recommended for proper diagnosis and treatment planning.",
        "Medium": "Your profile shows moderate risk factors for PCOS. Lifestyle modifications and regular monitoring can significantly improve your health outcomes.",
        "Low": "Your current profile indicates low risk for PCOS. Continue maintaining healthy habits and monitor any changes in your symptoms."
    }
    Story.append(Paragraph(f"<i>{risk_explanations.get(assessment.risk_level, '')}</i>", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Sleep Cycle Recommendations
    Story.append(Paragraph("<b>🌙 Personalized Sleep Cycle Plan</b>", styles["Heading2"]))
    Story.append(Paragraph("<i>Quality sleep is crucial for hormonal balance and PCOS management:</i>", styles["Normal"]))
    Story.append(Spacer(1, 12))
    
    # Sleep schedule based on age and symptoms
    if patient_data.age < 25:
        bedtime = "10:30 PM"
        wake_time = "7:00 AM"
    elif patient_data.age < 40:
        bedtime = "10:00 PM"
        wake_time = "6:30 AM"
    else:
        bedtime = "9:30 PM"
        wake_time = "6:00 AM"
    
    Story.append(Paragraph(f"<b>Recommended Sleep Schedule:</b>", styles["Heading3"]))
    Story.append(Paragraph(f"• Bedtime: {bedtime}", styles["Normal"]))
    Story.append(Paragraph(f"• Wake time: {wake_time}", styles["Normal"]))
    Story.append(Paragraph("• Total sleep: 8.5 hours (optimal for hormone regulation)", styles["Normal"]))
    Story.append(Spacer(1, 12))
    
    Story.append(Paragraph("<b>Sleep Optimization Tips:</b>", styles["Heading3"]))
    sleep_tips = [
        "Create a dark, cool environment (65-68°F)",
        "No screens 1 hour before bedtime",
        "Practice relaxation techniques (deep breathing, meditation)",
        "Avoid caffeine after 2 PM",
        "Use blackout curtains or eye mask",
        "Keep a consistent sleep schedule, even on weekends"
    ]
    
    for tip in sleep_tips:
        Story.append(Paragraph(f"• {tip}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Water Intake Recommendations
    Story.append(Paragraph("<b>💧 Daily Water Intake Plan</b>", styles["Heading2"]))
    Story.append(Paragraph("<i>Proper hydration supports metabolism and helps manage PCOS symptoms:</i>", styles["Normal"]))
    Story.append(Spacer(1, 12))
    
    # Calculate water needs based on weight (BMI * height estimate)
    estimated_weight = patient_data.bmi * 1.65 * 1.65  # Assuming average height
    daily_water = max(2.5, estimated_weight * 0.035)  # 35ml per kg body weight
    
    Story.append(Paragraph(f"<b>Your Daily Water Target: {daily_water:.1f} liters ({daily_water * 4.2:.0f} glasses)</b>", styles["Heading3"]))
    Story.append(Spacer(1, 12))
    
    Story.append(Paragraph("<b>Hydration Schedule:</b>", styles["Heading3"]))
    Story.append(Paragraph("• Upon waking: 2 glasses (500ml) - kickstart metabolism", styles["Normal"]))
    Story.append(Paragraph("• Before breakfast: 1 glass (250ml)", styles["Normal"]))
    Story.append(Paragraph("• Mid-morning: 1-2 glasses (250-500ml)", styles["Normal"]))
    Story.append(Paragraph("• Before lunch: 1 glass (250ml)", styles["Normal"]))
    Story.append(Paragraph("• Afternoon: 2 glasses (500ml)", styles["Normal"]))
    Story.append(Paragraph("• Before dinner: 1 glass (250ml)", styles["Normal"]))
    Story.append(Paragraph("• Evening: 1 glass (250ml) - 2 hours before bed", styles["Normal"]))
    Story.append(Spacer(1, 12))
    
    Story.append(Paragraph("<b>Hydration Boosters for PCOS:</b>", styles["Heading3"]))
    hydration_tips = [
        "Add lemon or cucumber for flavor and detox benefits",
        "Green tea counts toward daily intake (limit 2-3 cups)",
        "Herbal teas: spearmint, cinnamon, or chamomile",
        "Set hourly water reminders on your phone",
        "Use a marked water bottle to track intake",
        "Drink extra water during exercise or hot weather"
    ]
    
    for tip in hydration_tips:
        Story.append(Paragraph(f"• {tip}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # BMI and Weight Recommendations
    Story.append(Paragraph("<b>⚖️ Optimal Weight & BMI Goals</b>", styles["Heading2"]))
    Story.append(Paragraph("<i>Achieving a healthy BMI can significantly improve PCOS symptoms:</i>", styles["Normal"]))
    Story.append(Spacer(1, 12))
    
    # Calculate ideal weight range (assuming average height of 1.65m)
    height_estimate = 1.65  # meters
    ideal_bmi_low = 18.5
    ideal_bmi_high = 24.9
    ideal_weight_low = ideal_bmi_low * height_estimate * height_estimate
    ideal_weight_high = ideal_bmi_high * height_estimate * height_estimate
    current_weight = patient_data.bmi * height_estimate * height_estimate
    
    Story.append(Paragraph(f"<b>Current BMI: {patient_data.bmi:.1f} ({bmi_category})</b>", styles["Heading3"]))
    Story.append(Paragraph(f"<b>Healthy BMI Range: 18.5 - 24.9</b>", styles["Heading3"]))
    Story.append(Paragraph(f"<b>Recommended Weight Range: {ideal_weight_low:.1f} - {ideal_weight_high:.1f} kg</b>", styles["Heading3"]))
    
    if patient_data.bmi > 24.9:
        weight_to_lose = current_weight - ideal_weight_high
        Story.append(Paragraph(f"<b>Weight Loss Goal: {weight_to_lose:.1f} kg to reach healthy BMI</b>", styles["Normal"]))
        Story.append(Paragraph("<b>Recommended Rate:</b> 0.5-1 kg per week (safe and sustainable)", styles["Normal"]))
    elif patient_data.bmi < 18.5:
        weight_to_gain = ideal_weight_low - current_weight
        Story.append(Paragraph(f"<b>Weight Gain Goal: {weight_to_gain:.1f} kg to reach healthy BMI</b>", styles["Normal"]))
        Story.append(Paragraph("<b>Recommended Rate:</b> 0.25-0.5 kg per week", styles["Normal"]))
    else:
        Story.append(Paragraph("<b>✅ Your BMI is in the healthy range! Focus on maintaining current weight.</b>", styles["Normal"]))
    
    Story.append(Spacer(1, 12))
    
    Story.append(Paragraph("<b>PCOS Weight Management Benefits:</b>", styles["Heading3"]))
    weight_benefits = [
        "Even 5-10% weight loss can restore ovulation",
        "Improved insulin sensitivity and blood sugar control",
        "Reduced androgen levels (less acne and hirsutism)",
        "Better fertility outcomes",
        "Decreased risk of diabetes and heart disease",
        "Improved mood and energy levels"
    ]
    
    for benefit in weight_benefits:
        Story.append(Paragraph(f"• {benefit}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Symptoms Analysis
    Story.append(Paragraph("<b>Symptom Analysis & Impact</b>", styles["Heading2"]))
    Story.append(Paragraph("Your reported symptoms and their potential impact:", styles["Normal"]))
    Story.append(Spacer(1, 8))
    
    symptom_details = {
        "acne": "May indicate elevated androgen levels. Consider hormonal treatments and skincare routine.",
        "weight gain": "Often linked to insulin resistance. Focus on low-GI diet and regular exercise.",
        "mood swings": "Hormonal fluctuations can affect mood. Stress management and regular sleep are crucial.",
        "bloating": "May be related to insulin resistance or digestive issues. Monitor food triggers.",
        "hair loss": "Androgenic alopecia is common in PCOS. Early intervention can help prevent progression.",
        "excess facial/body hair (hirsutism)": "Indicates high androgen levels. Medical treatment options are available.",
        "pelvic pain": "May indicate ovarian cysts. Regular gynecological check-ups are important.",
        "difficulty conceiving": "PCOS can affect ovulation. Fertility treatments can be highly effective."
    }
    
    for symptom in patient_data.symptoms:
        detail = symptom_details.get(symptom, "Monitor this symptom and discuss with your healthcare provider.")
        Story.append(Paragraph(f"• <b>{symptom.title()}</b>: {detail}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # AI Insights
    Story.append(Paragraph("<b>AI Health Insights & Recommendations</b>", styles["Heading2"]))
    for insight in assessment.insights:
        Story.append(Paragraph(f"• {insight}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Comprehensive Exercise Plan
    Story.append(Paragraph("<b>Your Personalized Exercise Plan</b>", styles["Heading2"]))
    Story.append(Paragraph("<i>Exercise is one of the most effective treatments for PCOS. Here's your customized plan:</i>", styles["Normal"]))
    Story.append(Spacer(1, 12))
    
    # Weekly Exercise Schedule
    Story.append(Paragraph("<b>Weekly Schedule:</b>", styles["Heading3"]))
    
    if patient_data.bmi > 25:
        Story.append(Paragraph("<b>Monday:</b> 30-min low-impact cardio + 15-min strength training", styles["Normal"]))
        Story.append(Paragraph("<b>Tuesday:</b> 45-min brisk walking + 10-min stretching", styles["Normal"]))
        Story.append(Paragraph("<b>Wednesday:</b> 30-min strength training + 15-min yoga", styles["Normal"]))
        Story.append(Paragraph("<b>Thursday:</b> 30-min swimming or cycling", styles["Normal"]))
        Story.append(Paragraph("<b>Friday:</b> 20-min HIIT + 20-min strength training", styles["Normal"]))
        Story.append(Paragraph("<b>Saturday:</b> 60-min nature walk or hiking", styles["Normal"]))
        Story.append(Paragraph("<b>Sunday:</b> 30-min restorative yoga + meditation", styles["Normal"]))
    else:
        Story.append(Paragraph("<b>Monday:</b> 25-min moderate cardio + 20-min strength training", styles["Normal"]))
        Story.append(Paragraph("<b>Tuesday:</b> 30-min yoga flow + 15-min core work", styles["Normal"]))
        Story.append(Paragraph("<b>Wednesday:</b> 30-min strength training + 15-min stretching", styles["Normal"]))
        Story.append(Paragraph("<b>Thursday:</b> 25-min cardio + 15-min flexibility work", styles["Normal"]))
        Story.append(Paragraph("<b>Friday:</b> 20-min HIIT + 20-min yoga", styles["Normal"]))
        Story.append(Paragraph("<b>Saturday:</b> 45-min recreational activity (dancing, sports)", styles["Normal"]))
        Story.append(Paragraph("<b>Sunday:</b> 30-min gentle yoga + meditation", styles["Normal"]))
    
    Story.append(Spacer(1, 18))
    
    # Exercise Resources
    Story.append(Paragraph("<b>Recommended YouTube Channels & Videos:</b>", styles["Heading3"]))
    exercise_resources = [
        "'PCOS weight loss workout' - FitnessBlender channel",
        "'Yoga for PCOS' - Yoga with Adriene",
        "'HIIT for hormonal balance' - MadFit channel",
        "'Strength training for beginners' - Natacha Océane",
        "'PCOS meditation' - Headspace or Calm apps",
        "'Low impact cardio PCOS' - POPSUGAR Fitness"
    ]
    
    for resource in exercise_resources:
        Story.append(Paragraph(f"• {resource}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Comprehensive Nutrition Plan
    Story.append(Paragraph("<b>Your Complete Nutrition Guide</b>", styles["Heading2"]))
    Story.append(Paragraph("<i>Nutrition is crucial for managing PCOS. Follow this detailed plan:</i>", styles["Normal"]))
    Story.append(Spacer(1, 12))
    
    # Daily Meal Structure
    Story.append(Paragraph("<b>Daily Meal Structure:</b>", styles["Heading3"]))
    Story.append(Paragraph("<b>Breakfast (7-8 AM):</b> Protein + Complex carbs + Healthy fats", styles["Normal"]))
    Story.append(Paragraph("Example: Greek yogurt with berries and nuts, or eggs with avocado toast", styles["Normal"]))
    Story.append(Paragraph("<b>Mid-Morning Snack (10 AM):</b> Small protein-rich snack", styles["Normal"]))
    Story.append(Paragraph("Example: Handful of almonds or apple with peanut butter", styles["Normal"]))
    Story.append(Paragraph("<b>Lunch (12-1 PM):</b> Lean protein + Vegetables + Complex carbs", styles["Normal"]))
    Story.append(Paragraph("Example: Grilled chicken salad with quinoa and olive oil dressing", styles["Normal"]))
    Story.append(Paragraph("<b>Afternoon Snack (3-4 PM):</b> Balanced mini-meal", styles["Normal"]))
    Story.append(Paragraph("Example: Hummus with vegetables or Greek yogurt with cinnamon", styles["Normal"]))
    Story.append(Paragraph("<b>Dinner (6-7 PM):</b> Protein + Vegetables + Small portion of carbs", styles["Normal"]))
    Story.append(Paragraph("Example: Baked salmon with roasted vegetables and sweet potato", styles["Normal"]))
    Story.append(Spacer(1, 18))
    
    # Foods to Include/Avoid
    Story.append(Paragraph("<b>Foods to Include Daily:</b>", styles["Heading3"]))
    include_foods = [
        "Lean proteins: Fish, chicken, tofu, legumes",
        "Complex carbs: Quinoa, brown rice, oats, sweet potatoes",
        "Healthy fats: Avocado, nuts, seeds, olive oil",
        "High-fiber vegetables: Broccoli, spinach, Brussels sprouts",
        "Anti-inflammatory foods: Berries, turmeric, green tea",
        "Probiotic foods: Greek yogurt, kefir, sauerkraut"
    ]
    
    for food in include_foods:
        Story.append(Paragraph(f"• {food}", styles["Normal"]))
    
    Story.append(Spacer(1, 12))
    Story.append(Paragraph("<b>Foods to Limit or Avoid:</b>", styles["Heading3"]))
    avoid_foods = [
        "Refined sugars and processed sweets",
        "White bread, pasta, and refined grains",
        "Sugary drinks and fruit juices",
        "Processed and fried foods",
        "Excessive caffeine (limit to 1-2 cups coffee/day)",
        "Trans fats and hydrogenated oils"
    ]
    
    for food in avoid_foods:
        Story.append(Paragraph(f"• {food}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Supplement Recommendations
    Story.append(Paragraph("<b>Supplement Recommendations</b>", styles["Heading2"]))
    Story.append(Paragraph("<i>Always consult your healthcare provider before starting any supplements:</i>", styles["Normal"]))
    
    supplement_recommendations = [
        "<b>Inositol (2-4g daily):</b> Helps improve insulin sensitivity and ovulation",
        "<b>Vitamin D (1000-2000 IU daily):</b> Many women with PCOS are deficient",
        "<b>Omega-3 (1000mg daily):</b> Reduces inflammation and supports heart health",
        "<b>Magnesium (200-400mg daily):</b> Helps with insulin resistance and sleep",
        "<b>Chromium (200mcg daily):</b> May help with glucose metabolism",
        "<b>Probiotics:</b> Support gut health and may help with weight management"
    ]
    
    for supplement in supplement_recommendations:
        Story.append(Paragraph(f"• {supplement}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Medication Management
    Story.append(Paragraph("<b>Medication & Treatment Reminders</b>", styles["Heading2"]))
    
    med_reminders = []
    if patient_data.bmi > 25:
        med_reminders.append("<b>Metformin:</b> Discuss with doctor - helps with insulin resistance and weight management")
    
    if "acne" in patient_data.symptoms:
        med_reminders.append("<b>Hormonal contraceptives:</b> May help with acne and irregular periods")
    
    if "excess facial/body hair (hirsutism)" in patient_data.symptoms:
        med_reminders.append("<b>Anti-androgen medications:</b> Spironolactone may help reduce excess hair growth")
    
    if assessment.risk_level in ["Medium", "High"]:
        med_reminders.extend([
            "<b>Ovulation induction:</b> If trying to conceive, discuss Clomid or Letrozole",
            "<b>Regular monitoring:</b> Blood sugar, hormone levels, and lipid profile"
        ])
    
    med_reminders.extend([
        "<b>Medication adherence:</b> Set daily reminders on your phone",
        "<b>Side effect tracking:</b> Keep a log of any medication side effects",
        "<b>Regular check-ins:</b> Schedule follow-ups with your healthcare team"
    ])
    
    for reminder in med_reminders:
        Story.append(Paragraph(f"• {reminder}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Lifestyle Management
    Story.append(Paragraph("<b>Lifestyle Management Strategies</b>", styles["Heading2"]))
    
    lifestyle_tips = [
        "<b>Sleep hygiene:</b> Aim for 7-9 hours of quality sleep nightly",
        "<b>Stress management:</b> Practice meditation, deep breathing, or journaling daily",
        "<b>Cycle tracking:</b> Use apps like Clue or Flo to monitor your menstrual cycle",
        "<b>Weight management:</b> Even 5-10% weight loss can significantly improve symptoms",
        "<b>Skin care:</b> Use gentle, non-comedogenic products for acne management",
        "<b>Hair care:</b> Consider laser hair removal or electrolysis for hirsutism",
        "<b>Support groups:</b> Join PCOS support communities online or locally",
        "<b>Regular check-ups:</b> Annual gynecological exams and blood work"
    ]
    
    for tip in lifestyle_tips:
        Story.append(Paragraph(f"• {tip}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Symptom Tracking Guide
    Story.append(Paragraph("<b>Symptom Tracking Guide</b>", styles["Heading2"]))
    Story.append(Paragraph("Track these daily to monitor your progress:", styles["Normal"]))
    
    tracking_items = [
        "Menstrual cycle dates and flow intensity",
        "Daily weight (same time, same conditions)",
        "Energy levels (1-10 scale)",
        "Mood changes and stress levels",
        "Sleep quality and duration",
        "Exercise completed and intensity",
        "Meals and snacks consumed",
        "Symptoms experienced (acne, bloating, etc.)",
        "Medication adherence"
    ]
    
    for item in tracking_items:
        Story.append(Paragraph(f"• {item}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Follow-up Schedule
    Story.append(Paragraph("<b>Your Follow-up Schedule</b>", styles["Heading2"]))
    followup_schedule = [
        "<b>Week 1-2:</b> Start lifestyle changes, begin symptom tracking",
        "<b>Month 1:</b> Follow-up with primary care physician, review progress",
        "<b>Month 2:</b> Assess exercise routine effectiveness, adjust as needed",
        "<b>Month 3:</b> Comprehensive symptom reassessment, blood work if needed",
        "<b>Month 6:</b> Full hormone panel, insulin resistance testing",
        "<b>Month 12:</b> Annual comprehensive PCOS evaluation",
        "<b>Ongoing:</b> Quarterly check-ins with healthcare team"
    ]
    
    for item in followup_schedule:
        Story.append(Paragraph(f"• {item}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Emergency Warning Signs
    Story.append(Paragraph("<b>When to Seek Immediate Medical Attention</b>", styles["Heading2"]))
    warning_signs = [
        "Severe pelvic pain that doesn't improve with rest",
        "Heavy menstrual bleeding (soaking a pad/tampon every hour)",
        "Signs of diabetes: excessive thirst, frequent urination, blurred vision",
        "Severe mood changes or thoughts of self-harm",
        "Sudden weight gain or loss (>10 lbs in a month)",
        "Chest pain or difficulty breathing during exercise"
    ]
    
    for sign in warning_signs:
        Story.append(Paragraph(f"• {sign}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Resources and Support
    Story.append(Paragraph("<b>Additional Resources & Support</b>", styles["Heading2"]))
    resources = [
        "PCOS Foundation: pcosaa.org",
        "PCOS Challenge: pcoschallenge.org",
        "Verity PCOS (UK): verity-pcos.org.uk",
        "PCOS Nutrition Center: pcosnutrition.com",
        "MyFitnessPal app for food tracking",
        "Headspace or Calm apps for meditation",
        "Local PCOS support groups (search Facebook)"
    ]
    
    for resource in resources:
        Story.append(Paragraph(f"• {resource}", styles["Normal"]))
    Story.append(Spacer(1, 24))
    
    # Footer
    Story.append(Paragraph("<b>Important Disclaimer</b>", styles["Heading3"]))
    Story.append(Paragraph("<i>This report is generated by OvaVista AI and is for informational and educational purposes only. It is not a substitute for professional medical advice, diagnosis, or treatment. Always consult with qualified healthcare professionals for medical decisions. The recommendations in this report should be discussed with your healthcare provider before implementation.</i>", styles["Normal"]))
    Story.append(Spacer(1, 12))
    Story.append(Paragraph(f"<i>Report generated on: {datetime.datetime.now().strftime('%B %d, %Y at %I:%M %p')}</i>", styles["Normal"]))
    Story.append(Paragraph("<i>For questions about this report, please consult your healthcare provider.</i>", styles["Normal"]))
    
    doc.build(Story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes