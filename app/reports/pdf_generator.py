"""
ReportLab PDF generator for CarbonWise AI carbon footprint reports.
"""
import os
from typing import Any, Dict, List
from datetime import datetime

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle,
    HRFlowable, KeepTogether,
)


# ── Colour palette ─────────────────────────────────────────────────────────────
GREEN = colors.HexColor("#2d7a4f")
LIGHT_GREEN = colors.HexColor("#e8f5e9")
DARK_GREY = colors.HexColor("#333333")
MID_GREY = colors.HexColor("#666666")
LIGHT_GREY = colors.HexColor("#f5f5f5")
AMBER = colors.HexColor("#f59e0b")
RED = colors.HexColor("#ef4444")


def _status_colour(status: str) -> colors.Color:
    if status == "VERIFIED":
        return GREEN
    if status == "PARTIALLY_VERIFIED":
        return AMBER
    return RED


def generate_pdf(report: Dict[str, Any], output_dir: str) -> str:
    """
    Generate a PDF report and save to output_dir/{assessment_id}.pdf.
    Returns the full path to the PDF.
    """
    os.makedirs(output_dir, exist_ok=True)
    assessment_id = report.get("assessment_id", "unknown")
    output_path = os.path.join(output_dir, f"{assessment_id}.pdf")

    doc = SimpleDocTemplate(
        output_path,
        pagesize=A4,
        rightMargin=2 * cm,
        leftMargin=2 * cm,
        topMargin=2 * cm,
        bottomMargin=2 * cm,
        title=f"CarbonWise AI Report - {assessment_id}",
        author="CarbonWise AI",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "CWTitle", parent=styles["Title"],
        textColor=GREEN, fontSize=20, spaceAfter=6,
    )
    h1_style = ParagraphStyle(
        "CWH1", parent=styles["Heading1"],
        textColor=GREEN, fontSize=14, spaceBefore=14, spaceAfter=4,
    )
    h2_style = ParagraphStyle(
        "CWH2", parent=styles["Heading2"],
        textColor=DARK_GREY, fontSize=11, spaceBefore=10, spaceAfter=3,
    )
    body_style = ParagraphStyle(
        "CWBody", parent=styles["Normal"],
        textColor=DARK_GREY, fontSize=9, leading=13,
    )
    small_style = ParagraphStyle(
        "CWSmall", parent=styles["Normal"],
        textColor=MID_GREY, fontSize=7.5, leading=11,
    )
    disclaimer_style = ParagraphStyle(
        "CWDisclaimer", parent=styles["Normal"],
        textColor=MID_GREY, fontSize=7, leading=10,
        borderPad=4, backColor=LIGHT_GREY,
    )

    story = []

    # ── Header ─────────────────────────────────────────────────────────────────
    story.append(Paragraph("🌱 CarbonWise AI", title_style))
    story.append(Paragraph("Carbon Footprint Assessment Report", h2_style))
    story.append(HRFlowable(width="100%", color=GREEN, thickness=2))
    story.append(Spacer(1, 0.3 * cm))

    gen_at = report.get("generated_at", datetime.utcnow().isoformat())[:19].replace("T", " ")
    story.append(Paragraph(
        f"<b>Assessment ID:</b> {assessment_id} &nbsp;&nbsp; "
        f"<b>Type:</b> {report.get('assessment_type', 'N/A').upper()} &nbsp;&nbsp; "
        f"<b>Period:</b> {report.get('reporting_period', 'monthly')} &nbsp;&nbsp; "
        f"<b>Generated:</b> {gen_at} UTC",
        body_style,
    ))
    story.append(Spacer(1, 0.5 * cm))

    # ── Summary box ────────────────────────────────────────────────────────────
    calc = report.get("calculation_summary", {})
    total_kg = calc.get("total_kg_co2e", 0)
    total_t = calc.get("total_tonnes_co2e", 0)
    hotspots = calc.get("hotspots", [])

    story.append(Paragraph("Emissions Summary", h1_style))
    summary_data = [
        ["Total Emissions", f"{total_kg:,.2f} kg CO₂e / {total_t:.4f} tonnes CO₂e"],
        ["Reporting Period", report.get("reporting_period", "monthly")],
        ["Top Hotspots", ", ".join(hotspots) if hotspots else "N/A"],
    ]
    if calc.get("per_person_kg_co2e"):
        summary_data.insert(1, ["Per Person", f"{calc['per_person_kg_co2e']:.2f} kg CO₂e"])

    summary_table = Table(summary_data, colWidths=[5 * cm, 12 * cm])
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (0, -1), LIGHT_GREEN),
        ("TEXTCOLOR", (0, 0), (0, -1), GREEN),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("ROWBACKGROUNDS", (1, 0), (1, -1), [colors.white, LIGHT_GREY]),
        ("GRID", (0, 0), (-1, -1), 0.5, colors.lightgrey),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 0.4 * cm))

    # ── Emissions breakdown table ───────────────────────────────────────────────
    story.append(Paragraph("Emissions by Category", h1_style))
    breakdown = report.get("emission_breakdown", [])
    if breakdown:
        table_data = [
            ["Category", "Activity", "Value", "Unit", "CO₂e (kg)", "Source"],
        ]
        for row in breakdown:
            table_data.append([
                str(row.get("category", "")),
                str(row.get("activity_type", ""))[:30],
                str(row.get("activity_value", "")),
                str(row.get("activity_unit", "")),
                f"{row.get('emissions_kg_co2e', 0):,.3f}",
                str(row.get("factor_source", ""))[:25],
            ])
        t = Table(table_data, colWidths=[2.8*cm, 3.5*cm, 1.8*cm, 1.8*cm, 2.2*cm, 4.9*cm])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), GREEN),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, LIGHT_GREY]),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(t)
    else:
        story.append(Paragraph("No emission breakdown available.", body_style))

    story.append(Spacer(1, 0.4 * cm))

    # ── Methodology note ───────────────────────────────────────────────────────
    if calc.get("methodology_note"):
        story.append(Paragraph("Methodology", h1_style))
        story.append(Paragraph(calc["methodology_note"], body_style))
        story.append(Spacer(1, 0.3 * cm))

    # ── Recommendations ────────────────────────────────────────────────────────
    story.append(Paragraph("Recommendations", h1_style))
    recs = report.get("recommendations", [])
    if recs:
        for i, rec in enumerate(recs, 1):
            vstatus = rec.get("verification_status", "UNVERIFIED")
            vstatus_col = _status_colour(vstatus)
            rec_elements = [
                Paragraph(
                    f"<b>{i}. {rec.get('title', 'Untitled')}</b> "
                    f"[Priority: {rec.get('priority', 'N/A').upper()}] "
                    f"[{vstatus}]",
                    h2_style,
                ),
                Paragraph(rec.get("description", ""), body_style),
            ]
            steps = rec.get("implementation_steps", [])
            if steps:
                step_text = " ".join(f"<br/>  {j+1}. {s}" for j, s in enumerate(steps))
                rec_elements.append(Paragraph(f"<b>Steps:</b>{step_text}", small_style))
            pct = rec.get("estimated_reduction_pct", "")
            if pct:
                rec_elements.append(
                    Paragraph(f"<b>Estimated reduction:</b> {pct}", small_style)
                )
            co_ben = rec.get("co_benefits", [])
            if co_ben:
                rec_elements.append(
                    Paragraph(f"<b>Co-benefits:</b> {', '.join(co_ben)}", small_style)
                )
            story.append(KeepTogether(rec_elements))
            story.append(Spacer(1, 0.2 * cm))
    else:
        story.append(Paragraph("No recommendations generated.", body_style))

    story.append(Spacer(1, 0.4 * cm))

    # ── Verification summary ───────────────────────────────────────────────────
    ver_sum = report.get("verification_summary", {})
    if ver_sum:
        story.append(Paragraph("Verification Summary", h1_style))
        ver_data = [
            ["Verified", str(ver_sum.get("verified", 0))],
            ["Partially Verified", str(ver_sum.get("partially_verified", 0))],
            ["Unverified", str(ver_sum.get("unverified", 0))],
            ["Total", str(ver_sum.get("total", 0))],
        ]
        vt = Table(ver_data, colWidths=[5 * cm, 3 * cm])
        vt.setStyle(TableStyle([
            ("GRID", (0, 0), (-1, -1), 0.3, colors.lightgrey),
            ("FONTSIZE", (0, 0), (-1, -1), 9),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(vt)
        story.append(Spacer(1, 0.3 * cm))

    # ── Sources ────────────────────────────────────────────────────────────────
    sources = report.get("sources", [])
    if sources:
        story.append(Paragraph("Sources", h1_style))
        for s in sources[:10]:
            story.append(Paragraph(
                f"• {s.get('title', '')} — {s.get('url', '')}", small_style
            ))
        story.append(Spacer(1, 0.3 * cm))

    # ── Disclaimer ─────────────────────────────────────────────────────────────
    story.append(HRFlowable(width="100%", color=colors.lightgrey, thickness=0.5))
    story.append(Spacer(1, 0.2 * cm))
    story.append(Paragraph(report.get("disclaimer", ""), disclaimer_style))

    doc.build(story)
    return output_path
