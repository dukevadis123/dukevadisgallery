import io
import os
from decimal import Decimal

from django.conf import settings
from django.utils.text import slugify
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import mm, cm
from reportlab.lib.colors import HexColor, black, white
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    BaseDocTemplate, Frame, PageTemplate, Paragraph, Spacer,
    Image as RLImage, Table, TableStyle, PageBreak,
)
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing, Rect, Line
from reportlab.graphics import renderPDF

GOLD = HexColor("#d4af37")
GOLD_LIGHT = HexColor("#e8c76a")
GOLD_DARK = HexColor("#b8962f")
DARK = HexColor("#08080a")
DARK_CARD = HexColor("#1a1a20")
WHITE = HexColor("#ffffff")
GRAY = HexColor("#999999")
LIGHT_GRAY = HexColor("#cccccc")

WIDTH, HEIGHT = A4

MARGIN = 25 * mm
CONTENT_WIDTH = WIDTH - 2 * MARGIN


def _hex_to_reportlab(color_hex):
    if isinstance(color_hex, str):
        return HexColor(color_hex)
    return color_hex


def build_certificate_pdf(certificate):
    from django.core.files.base import ContentFile

    buffer = io.BytesIO()

    doc = BaseDocTemplate(
        buffer,
        pagesize=A4,
        leftMargin=MARGIN,
        rightMargin=MARGIN,
        topMargin=MARGIN,
        bottomMargin=MARGIN,
        title=f"Certificate of Authenticity — {certificate.artwork.title}",
        author="DukeVadis Gallery",
        subject="Certificate of Authenticity",
    )

    frame = Frame(
        MARGIN + 4 * mm,
        MARGIN + 4 * mm,
        CONTENT_WIDTH - 8 * mm,
        HEIGHT - 2 * MARGIN - 8 * mm,
        id="main",
    )

    def draw_background(canvas, doc):
        canvas.saveState()
        canvas.setFillColor(DARK)
        canvas.rect(0, 0, WIDTH, HEIGHT, fill=1, stroke=0)
        canvas.setFillColor(HexColor("#0a0a0e"))
        canvas.rect(
            MARGIN + 2 * mm, MARGIN + 2 * mm,
            WIDTH - 2 * MARGIN - 4 * mm,
            HEIGHT - 2 * MARGIN - 4 * mm,
            fill=1, stroke=0,
        )
        canvas.restoreState()

    def draw_border(canvas, doc):
        canvas.saveState()
        canvas.setStrokeColor(GOLD)
        canvas.setLineWidth(2.5)
        canvas.rect(
            MARGIN + 1 * mm, MARGIN + 1 * mm,
            WIDTH - 2 * MARGIN - 2 * mm,
            HEIGHT - 2 * MARGIN - 2 * mm,
        )
        canvas.setStrokeColor(HexColor("#d4af37"))
        canvas.setLineWidth(0.5)
        canvas.rect(
            MARGIN + 0.5 * mm, MARGIN + 0.5 * mm,
            WIDTH - 2 * MARGIN - 1 * mm,
            HEIGHT - 2 * MARGIN - 1 * mm,
        )
        canvas.restoreState()

    template = PageTemplate(
        id="main",
        frames=[frame],
        onPage=draw_background,
        onPageEnd=draw_border,
    )

    doc.addPageTemplates([template])

    story = []
    sw = CONTENT_WIDTH - 8 * mm

    # --- Content ---

    snap = certificate.artwork_snapshot

    def make_style(name, **kwargs):
        defaults = dict(fontName="Helvetica", textColor=WHITE)
        defaults.update(kwargs)
        return ParagraphStyle(name, **defaults)

    # Section divider line
    def divider():
        d = Drawing(sw, 5)
        d.add(Line(0, 2.5, sw, 2.5, strokeColor=GOLD, strokeWidth=0.75))
        return d

    # Gold header line at top
    story.append(Spacer(1, 2 * mm))
    story.append(divider())
    story.append(Spacer(1, 8 * mm))

    # Gallery name
    story.append(Paragraph(
        "DUKEVADIS GALLERY",
        make_style("GalleryName", fontSize=14, textColor=GOLD, alignment=TA_CENTER,
                    letterSpacing=6, fontName="Helvetica-Bold"),
    ))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph(
        "CERTIFICATE OF AUTHENTICITY",
        make_style("COATitle", fontSize=26, textColor=GOLD_LIGHT, alignment=TA_CENTER,
                    fontName="Helvetica-Bold", leading=34),
    ))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(
        "This certifies that the artwork described below is an original creation",
        make_style("Sub", fontSize=9, textColor=GRAY, alignment=TA_CENTER, leading=14),
    ))
    story.append(Paragraph(
        "by DukeVadis and is guaranteed authentic.",
        make_style("Sub2", fontSize=9, textColor=GRAY, alignment=TA_CENTER, leading=14),
    ))
    story.append(Spacer(1, 10 * mm))
    story.append(divider())
    story.append(Spacer(1, 8 * mm))

    # Serial number
    story.append(Paragraph(
        f"SERIAL NUMBER: {certificate.serial_number}",
        make_style("Serial", fontSize=10, textColor=GOLD, alignment=TA_CENTER,
                    fontName="Helvetica-Bold", letterSpacing=3),
    ))
    story.append(Spacer(1, 10 * mm))

    # Artwork details table
    left_col = make_style("LC", fontSize=9, textColor=GRAY, alignment=TA_LEFT,
                           fontName="Helvetica", leading=16)
    right_col = make_style("RC", fontSize=11, textColor=WHITE, alignment=TA_LEFT,
                            fontName="Helvetica", leading=16)

    details = [
        ["Title", snap.get("title", "")],
        ["Artist", "DukeVadis"],
        ["Category", snap.get("category", "")],
        ["Type", snap.get("artwork_type", "")],
        ["Medium", snap.get("medium", "") or "—"],
        ["Year Created", str(snap.get("year_created", ""))],
        ["Dimensions",
         f'{snap.get("width_cm", "")} × {snap.get("height_cm", "")} cm'
         + (f' × {snap["depth_cm"]} cm' if snap.get("depth_cm") else "")],
    ]

    if snap.get("edition"):
        details.append(["Edition", f'Limited edition of {snap["edition"]}'])

    col_w = sw
    detail_col1 = col_w * 0.32
    detail_col2 = col_w * 0.60
    t = Table(details, colWidths=[detail_col1, detail_col2])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), DARK_CARD),
        ("TEXTCOLOR", (0, 0), (0, -1), GOLD),
        ("TEXTCOLOR", (1, 0), (1, -1), WHITE),
        ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
        ("FONTNAME", (1, 0), (1, -1), "Helvetica"),
        ("FONTSIZE", (0, 0), (-1, -1), 10),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("LEFTPADDING", (0, 0), (-1, -1), 10),
        ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("GRID", (0, 0), (-1, -1), 0.5, HexColor("#2a2a30")),
        ("LINEBELOW", (0, 0), (-1, 0), 1, GOLD),
    ]))
    story.append(t)

    story.append(Spacer(1, 12 * mm))
    story.append(divider())
    story.append(Spacer(1, 10 * mm))

    # Bottom section: QR code on left, Signature + Issue info on right
    qr_cell = []
    if certificate.qr_code_image and os.path.exists(certificate.qr_code_image.path):
        qr_path = certificate.qr_code_image.path
        qr_img = RLImage(qr_path, width=50 * mm, height=50 * mm)
        qr_cell.append(qr_img)
        qr_cell.append(Spacer(1, 2 * mm))
        qr_cell.append(Paragraph(
            "Scan to verify",
            make_style("QRLabel", fontSize=7, textColor=GRAY, alignment=TA_CENTER, leading=10),
        ))

    sig_cell = []
    sig_cell.append(Paragraph(
        "ISSUED TO", make_style("IssuedLabel", fontSize=8, textColor=GRAY, alignment=TA_RIGHT, leading=12),
    ))
    sig_cell.append(Paragraph(
        certificate.issued_to_name or "Collector",
        make_style("IssuedName", fontSize=12, textColor=WHITE, alignment=TA_RIGHT,
                    fontName="Helvetica-Bold", leading=16),
    ))
    sig_cell.append(Spacer(1, 4 * mm))
    sig_cell.append(Paragraph(
        "AUTHENTICATED BY", make_style("SigLabel", fontSize=8, textColor=GRAY, alignment=TA_RIGHT, leading=12),
    ))
    sig_cell.append(Spacer(1, 1 * mm))
    sig_cell.append(Paragraph(
        "DukeVadis",
        make_style("ArtistName", fontSize=14, textColor=GOLD, alignment=TA_RIGHT,
                    fontName="Helvetica-Bold", leading=20),
    ))
    sig_cell.append(Spacer(1, 2 * mm))
    sig_cell.append(Paragraph(
        f"Issued: {certificate.issued_date.strftime('%d %B %Y')}",
        make_style("Date", fontSize=8, textColor=GRAY, alignment=TA_RIGHT, leading=12),
    ))
    sig_cell.append(Paragraph(
        f'Verify: {certificate.verification_url}',
        make_style("URL", fontSize=6, textColor=GRAY, alignment=TA_RIGHT, leading=10),
    ))

    bottom_t = Table(
        [[qr_cell, sig_cell]],
        colWidths=[sw * 0.35, sw * 0.60],
    )
    bottom_t.setStyle(TableStyle([
        ("ALIGN", (0, 0), (0, 0), "CENTER"),
        ("ALIGN", (1, 0), (1, 0), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 0),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
    ]))
    story.append(bottom_t)

    story.append(Spacer(1, 8 * mm))
    story.append(divider())
    story.append(Spacer(1, 4 * mm))

    # Footer
    story.append(Paragraph(
        "This certificate is the official document of authenticity for the artwork described above. "
        "Any alteration or forgery will be prosecuted to the fullest extent of the law.",
        make_style("Footer", fontSize=6.5, textColor=HexColor("#555555"), alignment=TA_CENTER, leading=10),
    ))
    story.append(Spacer(1, 2 * mm))
    story.append(Paragraph(
        "DukeVadis Gallery &mdash; Where Art Transcends Boundaries",
        make_style("Footer2", fontSize=7, textColor=GOLD_DARK, alignment=TA_CENTER, leading=10),
    ))

    doc.build(story)
    buffer.seek(0)
    return ContentFile(buffer.read(), name="certificate.pdf")
