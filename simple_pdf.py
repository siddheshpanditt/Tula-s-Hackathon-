def create_pcos_report(patient_data, assessment, user_id_str):
    import io
    import datetime
    from reportlab.lib.pagesizes import letter
    from reportlab.lib.styles import getSampleStyleSheet
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
    
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter)
    styles = getSampleStyleSheet()
    
    Story = []
    Story.append(Paragraph("<b>OvaVista PCOS Risk Assessment Report</b>", styles["Title"]))
    Story.append(Paragraph(f"Date: {datetime.date.today().strftime('%B %d, %Y')}", styles["Normal"]))
    Story.append(Paragraph(f"Patient ID: {user_id_str}", styles["Normal"]))
    Story.append(Spacer(1, 0.5 * 72))
    
    # Risk Assessment
    Story.append(Paragraph(f"<b>Risk Level: {assessment.risk_level}</b>", styles["Heading2"]))
    Story.append(Paragraph(f"Probability: {assessment.probability_percent:.1f}%", styles["Normal"]))
    Story.append(Spacer(1, 0.3 * 72))
    
    # AI Insights
    Story.append(Paragraph("<b>AI Insights:</b>", styles["Heading2"]))
    for insight in assessment.insights:
        Story.append(Paragraph(f"• {insight}", styles["Normal"]))
    Story.append(Spacer(1, 0.3 * 72))
    
    # AI Exercise Recommendations
    Story.append(Paragraph("<b>AI Exercise Recommendations:</b>", styles["Heading2"]))
    if patient_data.bmi > 25:
        Story.append(Paragraph("• PCOS Weight Management Cardio (25-35 min, 5-6x/week) - Video: https://youtube.com/watch?v=pcos-cardio", styles["Normal"]))
    else:
        Story.append(Paragraph("• PCOS Maintenance Cardio (20-25 min, 4-5x/week) - Video: https://youtube.com/watch?v=pcos-maintain", styles["Normal"]))
    
    if 'mood swings' in patient_data.symptoms:
        Story.append(Paragraph("• Stress-Relief Yoga (20-30 min, Daily) - Video: https://youtube.com/watch?v=pcos-yoga", styles["Normal"]))
    
    Story.append(Spacer(1, 0.3 * 72))
    
    # AI Medication Reminders
    Story.append(Paragraph("<b>AI Medication Reminders:</b>", styles["Heading2"]))
    if patient_data.bmi > 30:
        Story.append(Paragraph("• Metformin: Twice daily with meals", styles["Normal"]))
    if patient_data.cycle_regularity in ['irregular', 'absent']:
        Story.append(Paragraph("• Birth Control Pills: Daily at same time", styles["Normal"]))
    Story.append(Paragraph("• Use medication reminder apps like Medisafe", styles["Normal"]))
    
    Story.append(Spacer(1, 0.3 * 72))
    Story.append(Paragraph("<b>Disclaimer:</b> This is an AI-generated report for educational purposes only. Consult healthcare professionals for medical advice.", styles["Normal"]))
    
    doc.build(Story)
    pdf_bytes = buffer.getvalue()
    buffer.close()
    return pdf_bytes