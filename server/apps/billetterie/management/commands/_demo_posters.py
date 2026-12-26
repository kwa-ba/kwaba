"""Posters of the demo events, drawn here: no photo to license, and nobody recognisable."""
import random
from io import BytesIO
from pathlib import Path

import reportlab
from django.core.files.base import ContentFile
from PIL import Image, ImageDraw, ImageFilter, ImageFont

SIZE = (900, 1125)
MARGIN = 70
# Has the French accents, unlike the font of Pillow; already installed for the PDF documents
FONT = Path(reportlab.__file__).parent / 'fonts' / 'VeraBd.ttf'


def _wrapped(draw: ImageDraw.ImageDraw, text: str, font, width: int) -> str:
    lines = ['']
    for word in text.split():
        longer = f'{lines[-1]} {word}'.strip()
        if lines[-1] and draw.textlength(longer, font=font) > width:
            lines.append(word)
        else:
            lines[-1] = longer
    return '\n'.join(lines)


def draw_poster(title: str, detail: str, colours: tuple[str, str, str]) -> ContentFile:
    """`colours`: background, then two lights. The same title always gives the same picture."""
    background, *lights = colours
    chance = random.Random(title)  # noqa: S311 (a drawing, not a secret)
    glow = Image.new('RGB', SIZE, background)
    draw = ImageDraw.Draw(glow)
    for n in range(7):
        radius = chance.randint(120, 330)
        x, y = chance.randint(0, SIZE[0]), chance.randint(0, SIZE[1] * 2 // 3)
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=lights[n % 2])
    image = Image.blend(Image.new('RGB', SIZE, background), glow.filter(ImageFilter.GaussianBlur(70)), .8)
    draw = ImageDraw.Draw(image)
    for n in range(4):
        radius = 90 + n * 75
        draw.ellipse((SIZE[0] - 230 - radius, 300 - radius, SIZE[0] - 230 + radius, 300 + radius), outline='#ffffff', width=3)
    large, small = ImageFont.truetype(FONT, 82), ImageFont.truetype(FONT, 32)
    text = _wrapped(draw, title, large, SIZE[0] - 2 * MARGIN)
    draw.multiline_text((MARGIN, SIZE[1] - 190), text, font=large, fill='#ffffff', anchor='ld', spacing=16,
                        stroke_width=2, stroke_fill=background)
    draw.text((MARGIN, SIZE[1] - 140), detail, font=small, fill='#ffffff')
    draw.text((MARGIN, SIZE[1] - 85), "Kwa-Ba · événement fictif", font=small, fill='#ffffff')
    content = BytesIO()
    image.save(content, 'JPEG', quality=85)
    return ContentFile(content.getvalue(), 'affiche.jpg')
