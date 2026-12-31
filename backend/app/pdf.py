from pathlib import Path
import re

from reportlab.pdfbase.pdfmetrics import registerFont
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.pdfgen.canvas import Canvas
from reportlab.pdfgen.textobject import bidiShapedText


registerFont(TTFont("NotoDevanagari", str(Path(__file__).with_name("fonts") / "NotoSansDevanagari_400Regular.ttf")))


def draw_qr(canvas: Canvas, value: str, x: float, y: float, size: float = 108) -> None:
    drawing = Drawing(size, size)
    drawing.add(QrCodeWidget(value, barWidth=size, barHeight=size))
    renderPDF.draw(drawing, canvas, x, y)


def draw_text(
    canvas: Canvas, text: str, x: float, y: float, width: float,
    size: int = 14, font: str = "Helvetica",
) -> None:
    shaping = bool(re.search(r"[\u0900-\u097F]", text))
    if shaping:
        font = "NotoDevanagari"
    length = canvas.stringWidth(text, font, size)
    if length > width:
        size *= width / length
    canvas.setFont(font, size)
    if not shaping:
        canvas.drawString(x, y, text)
        return
    # HarfBuzz infers the script from the first letter, so shape mixed-script runs separately.
    line = canvas.beginText(x, y)
    for run in re.findall(r"[\u0900-\u097f\u200c\u200d]+|[^\u0900-\u097f\u200c\u200d]+", text):
        shaped, _ = bidiShapedText(run, direction=None, fontName=font, fontSize=size, shaping=True)
        line.textOut(shaped)
    canvas.drawText(line)
