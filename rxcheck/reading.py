"""Read a photographed label two ways: the barcode with ZXing, the print with Tesseract."""

import re
from dataclasses import asdict, dataclass, field
from difflib import get_close_matches

import cv2
import numpy as np
import pytesseract
import zxingcpp

from rxcheck.catalog import NAMES
from rxcheck.labels import check_digit


@dataclass
class Reading:
    barcode: str | None = None  # the ten digit drug code
    printed: str | None = None  # the drug code as printed, dashes removed
    name: str | None = None
    strength: str | None = None
    unit: str | None = None
    boxes: list[dict] = field(default_factory=list)  # where things were found, as fractions of the image

    def as_dict(self) -> dict:
        return asdict(self)


def _box(kind: str, x: float, y: float, w: float, h: float, shape: tuple) -> dict:
    height, width = shape[:2]
    return {"kind": kind, "x": x / width, "y": y / height, "w": w / width, "h": h / height}


def read_barcode(gray: np.ndarray) -> tuple[str | None, np.ndarray | None]:
    formats = zxingcpp.BarcodeFormat.UPCA | zxingcpp.BarcodeFormat.EAN13
    for found in zxingcpp.read_barcodes(gray, formats=formats):
        # A UPC-A code comes back with a leading zero when read as EAN-13.
        digits = found.text[-12:]
        # Drug barcodes start with 3 and carry a check digit.
        if (
            len(digits) == 12
            and digits.isdigit()
            and digits[0] == "3"
            and check_digit(digits[:11]) == int(digits[11])
        ):
            at = found.position
            corners = [at.top_left, at.top_right, at.bottom_right, at.bottom_left]
            return digits[1:11], np.array([[c.x, c.y] for c in corners], dtype=np.float32)
    return None, None


def parse_text(words: list[str]) -> dict:
    """Pull the drug code, name and strength out of the words on a label."""
    text = " ".join(words)
    out: dict = {"printed": None, "name": None, "strength": None, "unit": None}
    code = re.search(r"\b(\d{4,5})\s*-\s*(\d{3,4})\s*-\s*(\d{1,2})\b", text)
    if code and len("".join(code.groups())) == 10:
        out["printed"] = "".join(code.groups())
    strength = re.search(r"(?<![\d.])(\d+(?:\.\d+)?)\s*(mg|mcg)\b", text, re.IGNORECASE)
    if strength:
        out["strength"], out["unit"] = f"{float(strength[1]):g}", strength[2].lower()
    plain = re.sub(r"[^a-z ]", " ", text.lower())
    plain = " ".join(plain.split())
    exact = [name for name in NAMES if re.search(rf"\b{name}\b", plain)]
    if exact:
        out["name"] = max(exact, key=len)
    else:
        parts = plain.split()
        for size in (2, 1):
            for i in range(len(parts) - size + 1):
                close = get_close_matches(" ".join(parts[i : i + size]), NAMES, n=1, cutoff=0.9)
                if close:
                    out["name"] = close[0]
                    return out
    return out


def read(image: np.ndarray) -> Reading:
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY) if image.ndim == 3 else image
    scale = 1400 / max(gray.shape)
    gray = cv2.resize(gray, None, fx=scale, fy=scale, interpolation=cv2.INTER_CUBIC)
    result = Reading()
    result.barcode, corners = read_barcode(gray)
    if corners is not None:
        x, y = corners.min(axis=0)
        w, h = corners.max(axis=0) - corners.min(axis=0)
        result.boxes.append(_box("barcode", float(x), float(y), float(w), float(h), gray.shape))
    data = pytesseract.image_to_data(gray, config="--psm 11", output_type=pytesseract.Output.DICT)
    lines: dict[tuple, list[int]] = {}
    for i, word in enumerate(data["text"]):
        if word.strip():
            lines.setdefault((data["block_num"][i], data["par_num"][i], data["line_num"][i]), []).append(i)
    ordered = sorted(lines.values(), key=lambda ids: min(data["top"][i] for i in ids))
    for key, value in parse_text([data["text"][i] for ids in ordered for i in ids]).items():
        setattr(result, key, value)
    for ids in ordered:
        found = parse_text([data["text"][i] for i in ids])
        kind = (
            "code"
            if found["printed"]
            else "name"
            if found["name"]
            else "strength"
            if found["strength"]
            else None
        )
        if kind:
            left = min(data["left"][i] for i in ids)
            top = min(data["top"][i] for i in ids)
            right = max(data["left"][i] + data["width"][i] for i in ids)
            bottom = max(data["top"][i] + data["height"][i] for i in ids)
            result.boxes.append(_box(kind, left, top, right - left, bottom - top, gray.shape))
    return result
