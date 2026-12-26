from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Image,
    Table, TableStyle, ListFlowable, ListItem
)
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.lib.pagesizes import letter
import os
from xml.sax.saxutils import escape


def generate_pdf_report(result: dict, website_url: str, file_path):

    doc = SimpleDocTemplate(str(file_path), pagesize=letter)
    elements = []

    styles = getSampleStyleSheet()

    # ===== Title =====
    elements.append(Paragraph("<b>DPDP Policy Evidence Review</b>", styles["Title"]))
    elements.append(Spacer(1, 0.3 * inch))

    # ===== Website Info =====
    elements.append(Paragraph(f"<b>Website:</b> {escape(website_url)}", styles["Normal"]))
    elements.append(Spacer(1, 0.2 * inch))

    # ===== Summary Box =====
    summary_data = [
        ["Policy Alignment Score", f"{result['overall_score']} %"],
        ["Review priority (heuristic)", result["risk_level"]],
        ["Checklist version", result["checklist_version"]]
    ]

    summary_table = Table(summary_data, colWidths=[3 * inch, 2 * inch])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, -1), colors.lightgrey),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica-Bold'),
        ('ALIGN', (1, 0), (-1, -1), 'CENTER'),
    ]))

    elements.append(summary_table)
    elements.append(Spacer(1, 0.4 * inch))

    # ===== Clause-wise Table =====
    elements.append(Paragraph("<b>Clause-wise Analysis</b>", styles["Heading2"]))
    elements.append(Spacer(1, 0.2 * inch))

    table_data = [["Review topic", "Score (%)", "Status"]]

    for clause, details in result["section_analysis"].items():
        table_data.append([
            Paragraph(escape(clause + " · " + details["section"]), styles["Normal"]),
            str(details["similarity_score"]),
            Paragraph(escape(details["status"]), styles["Normal"])
        ])

    clause_table = Table(table_data, colWidths=[3.0 * inch, 1.0 * inch, 1.5 * inch], repeatRows=1)

    clause_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('ALIGN', (1, 1), (-1, -1), 'CENTER'),
    ]))

    elements.append(clause_table)
    elements.append(Spacer(1, 0.4 * inch))

    # ===== Topics without a strong text match =====
    elements.append(Paragraph("<b>Topics without a strong text match</b>", styles["Heading2"]))
    elements.append(Spacer(1, 0.2 * inch))

    if result["missing_clauses"]:
        missing_list = [
            ListItem(Paragraph(clause, styles["Normal"]))
            for clause in result["missing_clauses"]
        ]
        elements.append(ListFlowable(missing_list, bulletType='bullet'))
    else:
        elements.append(Paragraph("No low-similarity scored topics found; this does not establish compliance.", styles["Normal"]))

    elements.append(Spacer(1, 0.4 * inch))

    # ===== Recommendations =====
    elements.append(Paragraph("<b>Manual review recommendations</b>", styles["Heading2"]))
    elements.append(Spacer(1, 0.2 * inch))

    recommendation_list = [
        ListItem(Paragraph(rec, styles["Normal"]))
        for rec in result["recommendations"]
    ]
    elements.append(ListFlowable(recommendation_list, bulletType='bullet'))

    elements.append(Spacer(1, 0.5 * inch))

    elements.append(Paragraph("<b>Evidence excerpts (review manually)</b>", styles["Heading2"]))
    for evidence in result.get("explanations", []):
        elements.append(Paragraph(escape(evidence["clause_title"] + " (" + evidence["section"] + "): " + evidence["policy_sentence"] + " — " + evidence["review_note"]), styles["Normal"]))
        elements.append(Spacer(1, 0.1 * inch))
    elements.append(Paragraph(escape(result.get("disclaimer", "")), styles["Normal"]))
    elements.append(Spacer(1, 0.2 * inch))

    # ===== Graph =====
    if os.path.exists(result["graph_path"]):
        elements.append(Paragraph("<b>Clause Similarity Graph</b>", styles["Heading2"]))
        elements.append(Spacer(1, 0.3 * inch))
        elements.append(Image(result["graph_path"], width=5.5 * inch, height=4.4 * inch))

    doc.build(elements)

    return str(file_path)