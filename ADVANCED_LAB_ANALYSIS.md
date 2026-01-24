# Advanced Lab Report Analysis

## Overview
The advanced lab analysis feature provides enhanced PCOS risk assessment by incorporating clinical laboratory values alongside basic patient data. This feature uses the risk tier system defined in `PCOS_Risk_Models.json` to provide more accurate and detailed risk assessments.

## New Backend Endpoint

### `/api/patient/advanced-analysis` (POST)
Performs advanced PCOS risk analysis using lab data combined with existing patient data.

**Request Body:**
```json
{
  "testosterone": 65.0,        // ng/dL (optional)
  "fsh": 4.2,                 // mIU/mL (optional)
  "lh": 12.8,                 // mIU/mL (optional)
  "insulin": 28.5,            // μU/mL (optional)
  "glucose": 105,             // mg/dL (optional)
  "cholesterol": 220,         // mg/dL (optional)
  "triglycerides": 180,       // mg/dL (optional)
  "vitamin_d": 18.5,          // ng/mL (optional)
  "thyroid_tsh": 3.2          // mIU/L (optional)
}
```

**Response:**
```json
{
  "risk_level": "Moderate",
  "probability_percent": 68.5,
  "insights": [
    "Risk factors are significant. A targeted low-carb/low-GI diet plan is highly recommended.",
    "Elevated testosterone levels indicate hyperandrogenism, a key PCOS criterion.",
    "LH/FSH ratio of 3.0 suggests hormonal imbalance typical of PCOS.",
    "Elevated fasting insulin suggests insulin resistance, common in PCOS."
  ]
}
```

## Risk Assessment Logic

The advanced analysis combines:

1. **Base Risk Score** from basic patient data (age, BMI, symptoms, cycle regularity)
2. **Lab-based Risk Factors:**
   - Testosterone > 50 ng/dL (+2 points)
   - LH/FSH ratio > 2.5 (+2 points)
   - Fasting insulin > 25 μU/mL (+2 points)
   - Fasting glucose > 100 mg/dL (+1 point)
   - Triglycerides > 150 mg/dL (+1 point)
   - Vitamin D < 30 ng/mL (+1 point)
   - TSH outside 0.5-4.0 mIU/L range (+1 point)

## Risk Tiers (from PCOS_Risk_Models.json)

- **Negligible** (≤10%): Minimal risk factors
- **Very Low** (≤25%): Low risk, continue healthy lifestyle
- **Low** (≤40%): Monitor symptoms, track cycle
- **Mild** (≤55%): Dietary changes, increase activity
- **Moderate** (≤65%): Significant risk, specialist consultation
- **Elevated** (≤75%): Urgent specialist consultation
- **High** (≤85%): Medical intervention necessary
- **Very High** (≤92%): Immediate medical review required
- **Extreme** (≤96%): Critical alert, severe imbalances
- **Critical** (100%): Emergency consultation recommended

## Frontend Integration

### New Lab Input Fields
Added to the "Clinical & Lab Metrics" section:
- Testosterone, FSH, LH (hormonal markers)
- Insulin, Glucose (metabolic markers)
- Cholesterol, Triglycerides (lipid profile)
- Vitamin D, TSH (additional markers)

### Advanced Analysis Button
- Validates that at least one lab value is entered
- Calls the new `/api/patient/advanced-analysis` endpoint
- Updates the risk assessment with more detailed results
- Displays lab-specific insights and recommendations

## Usage Flow

1. User completes basic assessment (personal data, symptoms)
2. User enters available lab values in the Clinical & Lab Metrics section
3. User clicks "Run Advanced PCOS Prediction (Using Lab Data)"
4. System performs enhanced analysis combining basic + lab data
5. Updated risk assessment displayed with lab-specific insights
6. PDF report generation includes advanced analysis results

## Benefits

- **More Accurate Risk Assessment**: Incorporates clinical markers
- **Personalized Insights**: Lab-specific recommendations
- **Clinical Relevance**: Uses established PCOS diagnostic criteria
- **Flexible Input**: Works with partial lab data
- **Tiered Risk System**: Detailed risk categorization from JSON model

## Testing

Run the test script to verify functionality:
```bash
python test_advanced_analysis.py
```

This will test the complete flow from authentication through advanced analysis.