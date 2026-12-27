"""A ticket as a PDF, joined to the e-mails (ADR-079): one file by ticket, so that each person gets only their own."""
from io import BytesIO
from pathlib import Path

import reportlab
from django.conf import settings
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A5
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas
from reportlab.platypus import Frame, KeepInFrame, Paragraph, Spacer

from apps.billetterie.domain.entities import Category, Event, Moment
from apps.billetterie.domain.entry import Pass
from shared.language.api import current_language, day_and_time, t

GREEN, INK, SOFT = HexColor('#0E4D47'), HexColor('#10231F'), HexColor('#5B6B67')
FONTS = Path(reportlab.__file__).parent / 'fonts'
WIDTH, HEIGHT = A5
HEAD, CODE = 46 * mm, 74 * mm


def _register() -> None:
    # Shipped with ReportLab, with the accents
    for name, file in (('Ticket', 'Vera.ttf'), ('Ticket-Bold', 'VeraBd.ttf')):
        if name not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(name, str(FONTS / file)))


def _text(value: str, size: float, colour=INK, *, bold: bool = False) -> Paragraph:
    # Typed by the organizer or the buyer: no markup
    value = value.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
    return Paragraph(value, ParagraphStyle('ticket', fontName='Ticket-Bold' if bold else 'Ticket', fontSize=size,
                                           leading=size * 1.3, textColor=colour, alignment=TA_CENTER))


def _block(canvas: Canvas, bottom: float, height: float, content: list) -> None:
    """A long title shrinks instead of pushing the rest out of the page."""
    width = WIDTH - 20 * mm
    frame = Frame(10 * mm, bottom, width, height, leftPadding=0, rightPadding=0, topPadding=0, bottomPadding=0)
    frame.addFromList([KeepInFrame(width, height, content, mode='shrink', vAlign='MIDDLE')], canvas)


def _code(canvas: Canvas, address: str, bottom: float) -> None:
    widget = QrCodeWidget(address, barLevel='M', barFillColor=INK)
    left, low, right, high = widget.getBounds()
    drawing = Drawing(CODE, CODE, transform=[CODE / (right - left), 0, 0, CODE / (high - low), 0, 0])
    drawing.add(widget)
    renderPDF.draw(drawing, canvas, (WIDTH - CODE) / 2, bottom)


def ticket_pdf(ticket: Pass, event: Event, moment: Moment, category: Category) -> bytes:
    """In the current language."""
    _register()
    output = BytesIO()
    canvas = Canvas(output, pagesize=A5, lang=current_language())
    canvas.setTitle(f'{event.title}, {ticket.number}')
    canvas.setAuthor('Kwa-Ba')
    canvas.setFillColor(GREEN)
    canvas.rect(0, HEIGHT - HEAD, WIDTH, HEAD, stroke=0, fill=1)
    _block(canvas, HEIGHT - HEAD + 5 * mm, HEAD - 10 * mm, [
        _text('KWA-BA', 9, white, bold=True), Spacer(0, 3 * mm), _text(category.name, 20, white, bold=True), Spacer(0, 2 * mm), _text(event.title, 12, white)])
    top = HEIGHT - HEAD - 3 * mm
    # The same address as on the site: an ordinary camera opens a page without any name (R24)
    _code(canvas, f'{settings.FRONTEND_URL}/e/{ticket.code}', top - CODE)
    people = t('billetterie.pdf_one_person' if ticket.places == 1 else 'billetterie.pdf_people', count=ticket.places)
    _block(canvas, 24 * mm, top - CODE - 26 * mm, [
        _text(ticket.holder, 15, bold=True), Spacer(0, 1 * mm), _text(f'{people} · {ticket.number}', 10, SOFT),
        Spacer(0, 4 * mm), _text(day_and_time(moment.starts_at), 12, bold=True), Spacer(0, 1 * mm), _text(moment.place, 11)])
    canvas.setStrokeColor(SOFT)
    canvas.setDash(3, 3)
    canvas.line(10 * mm, 22 * mm, WIDTH - 10 * mm, 22 * mm)
    _block(canvas, 5 * mm, 15 * mm, [_text(t('billetterie.pdf_once'), 8.5, SOFT)])
    canvas.showPage()
    canvas.save()
    return output.getvalue()
