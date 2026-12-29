"""Draw pharmacy stock bottle labels, with a real UPC-A barcode holding the drug code."""

from functools import cache
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from rxcheck.catalog import Package

WIDTH, HEIGHT = 900, 520
# UPC-A digit patterns for the left half. The right half is the same with bars and gaps swapped.
CODES = [
    "0001101",
    "0011001",
    "0010011",
    "0111101",
    "0100011",
    "0110001",
    "0101111",
    "0111011",
    "0110111",
    "0001011",
]
FONTS = Path("/usr/share/fonts/truetype/dejavu")


def check_digit(digits: str) -> int:
    odd = sum(int(d) for d in digits[0::2])
    even = sum(int(d) for d in digits[1::2])
    return (10 - (odd * 3 + even) % 10) % 10


def upc(ndc_digits: str) -> str:
    """Drug barcodes are UPC-A: a 3, the ten digit code, then a check digit."""
    body = "3" + ndc_digits
    return body + str(check_digit(body))


def bars(code: str) -> str:
    left = "".join(CODES[int(d)] for d in code[:6])
    right = "".join(CODES[int(d)].translate(str.maketrans("01", "10")) for d in code[6:])
    return "101" + left + "01010" + right + "101"


@cache
def font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont:
    name = "DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf"
    path = FONTS / name
    return ImageFont.truetype(str(path), size) if path.exists() else ImageFont.truetype(name, size)


def label(package: Package, barcode: bool = True) -> Image.Image:
    image = Image.new("RGB", (WIDTH, HEIGHT), "#fdfcf7")
    draw = ImageDraw.Draw(image)
    draw.text((40, 30), f"NDC {package.ndc}", font=font(34, True), fill="black")
    draw.text((WIDTH - 180, 30), "Rx only", font=font(32), fill="black")
    name = package.name.title()
    size = 60
    while draw.textlength(name, font=font(size, True)) > WIDTH - 80:
        size -= 2
    draw.text((40, 100), name, font=font(size, True), fill="black")
    draw.text((40, 185), f"{package.strength} {package.unit}", font=font(64, True), fill="black")
    draw.text((40, 278), package.form.title() + "s", font=font(34), fill="black")
    draw.text((40, 340), f"{package.count} count", font=font(30), fill="black")
    draw.text((40, 450), package.labeler[:34], font=font(26), fill="#333333")
    if barcode:
        module, x, top = 4, WIDTH - 4 * 95 - 50, 330
        code = upc(package.digits)
        for i, bit in enumerate(bars(code)):
            if bit == "1":
                draw.rectangle([x + i * module, top, x + (i + 1) * module - 1, top + 130], fill="black")
        draw.text(
            (x + 80, top + 138),
            " ".join([code[0], code[1:6], code[6:11], code[11]]),
            font=font(24),
            fill="black",
        )
    return image
