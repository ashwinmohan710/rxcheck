"""The demo's prescription queue and the bottles on the shelf for each order."""

import random
from dataclasses import dataclass

import cv2
import numpy as np

from rxcheck.catalog import BY_DIGITS, PACKAGES, Package
from rxcheck.labels import label

TABLET, LONG = "tablet", "extended-release tablet"


def find(name: str, strength: str, form: str = TABLET, nth: int = 0) -> Package:
    matches = [p for p in PACKAGES if (p.name, p.strength, p.form) == (name, strength, form)]
    return matches[min(nth, len(matches) - 1)]


@dataclass(frozen=True)
class Order:
    id: int
    patient: str
    package: Package
    quantity: int
    directions: str
    shelf: tuple[tuple[str, str], ...]  # (drug code, damage)


def _order(number: int, patient: str, quantity: int, directions: str, wanted: tuple, *others) -> Order:
    package = find(*wanted)
    shelf = [(package.digits, ""), *((find(*other).digits, "") for other in others)]
    # The same medicine from another maker, and a bottle with a torn barcode.
    shelf.append((find(*wanted, nth=3).digits, ""))
    shelf.append((find(*wanted, nth=1).digits, "torn" if number % 2 else "smeared"))
    random.Random(number).shuffle(shelf)
    return Order(number, patient, package, quantity, directions, tuple(dict.fromkeys(shelf)))


ORDERS = [
    _order(
        1,
        "R. Alvarez",
        30,
        "Take 1 tablet at bedtime for itching",
        ("hydroxyzine hydrochloride", "25"),
        ("hydralazine hydrochloride", "25"),
        ("hydroxyzine hydrochloride", "50"),
    ),
    _order(
        2,
        "M. Okafor",
        60,
        "Take 1 tablet with the evening meal",
        ("metformin hydrochloride", "500", LONG),
        ("metformin hydrochloride", "500"),
        ("metronidazole", "500"),
    ),
    _order(
        3,
        "T. Nguyen",
        60,
        "Take 1 tablet twice a day",
        ("clonidine hydrochloride", "0.1"),
        ("clonazepam", "1"),
        ("clonidine hydrochloride", "0.2"),
    ),
    _order(
        4,
        "D. Whitaker",
        30,
        "Take 1 tablet every morning",
        ("bupropion hydrochloride", "150", LONG),
        ("buspirone hydrochloride", "15"),
        ("bupropion hydrochloride", "100"),
    ),
    _order(
        5,
        "S. Haddad",
        21,
        "Take as directed for 7 days",
        ("prednisone", "5"),
        ("prednisolone", "5"),
        ("prednisone", "50"),
    ),
    _order(
        6,
        "J. Lindqvist",
        60,
        "Take 1 tablet twice a day",
        ("lamotrigine", "100"),
        ("lamivudine", "100"),
        ("lamotrigine", "200"),
    ),
]


def damaged_label(ndc: str, damage: str = "") -> np.ndarray:
    picture = cv2.cvtColor(np.array(label(BY_DIGITS[ndc])), cv2.COLOR_RGB2BGR)
    if damage in ("torn", "smeared"):
        picture[320:505, 460:880] = (140, 165, 185)  # the barcode is gone
    if damage == "smeared":
        picture[15:85, 25:520] = cv2.GaussianBlur(picture[15:85, 25:520], (0, 0), 9)  # and the printed code
    return picture


def snapshot(picture: np.ndarray, seed: int) -> np.ndarray:
    """A hand-held photo of the label: slightly tilted and soft, on the counter."""
    rng = random.Random(seed)
    picture = cv2.copyMakeBorder(picture, 40, 40, 40, 40, cv2.BORDER_CONSTANT, value=(46, 62, 28))
    height, width = picture.shape[:2]
    turn = cv2.getRotationMatrix2D((width / 2, height / 2), rng.uniform(-3, 3), 1)
    picture = cv2.warpAffine(picture, turn, (width, height), borderValue=(46, 62, 28))
    return cv2.GaussianBlur(picture, (0, 0), 0.6)
