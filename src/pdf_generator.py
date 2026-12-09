import io
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter, portrait
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer
from src.letterhead import (
    BOLD_FONT,
    REGULAR_FONT,
    Page1LetterheadBlock,
    clean_pdf_text,
    draw_letterhead_footer,
    get_letterhead_config,
)


def build_rti_pdf_bytes(title: str, body_text: str) -> bytes:
    """Compile the RTI / Public Records report using Page1LetterheadBlock and draw_letterhead_footer."""
    cfg = get_letterhead_config()
    buf = io.BytesIO()

    # Portrait letter width = 612pt; with 36pt left/right margins, content width = 540pt
    doc = SimpleDocTemplate(
        buf,
        pagesize=portrait(letter),
        leftMargin=36,
        rightMargin=36,
        topMargin=24,
        bottomMargin=44,
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "ReportTitle",
        parent=styles["Heading1"],
        fontName=BOLD_FONT,
        fontSize=13,
        textColor=colors.HexColor("#1A2B4C"),
        spaceBefore=10,
        spaceAfter=8,
    )
    section_style = ParagraphStyle(
        "SectionHeader",
        parent=styles["Heading2"],
        fontName=BOLD_FONT,
        fontSize=10.5,
        textColor=colors.HexColor("#0F172A"),
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "ReportBody",
        parent=styles["Normal"],
        fontName=REGULAR_FONT,
        fontSize=9.2,
        leading=13.5,
        textColor=colors.HexColor("#1E293B"),
        spaceAfter=4,
    )

    story = [
        Page1LetterheadBlock(cfg=cfg, width=540, height=68),
        Spacer(1, 8),
        Paragraph(clean_pdf_text(title), title_style),
    ]

    for raw_line in body_text.split("\n"):
        line = clean_pdf_text(raw_line)
        if not line:
            story.append(Spacer(1, 4))
            continue
        escaped = line.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        if line.startswith("RECORD:") or line.startswith("Q:") or line.startswith("Search:"):
            story.append(Paragraph(escaped, section_style))
        else:
            story.append(Paragraph(escaped, body_style))

    def _on_page(canvas, doc_obj):
        draw_letterhead_footer(canvas, doc_obj, cfg)

    doc.build(story, onFirstPage=_on_page, onLaterPages=_on_page)
    return buf.getvalue()
