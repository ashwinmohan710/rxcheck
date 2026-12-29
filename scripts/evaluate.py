"""Photograph the bottles badly and count what the checker does with them.

    python -m scripts.evaluate 400

Each trial takes an order and a bottle (right or wrong), tilts, warps, blurs, adds noise
and compression to the label, reads it and records the verdict.
"""

import json
import random
import sys
from pathlib import Path

import cv2
import numpy as np

from rxcheck.catalog import PACKAGES, Package
from rxcheck.labels import label
from rxcheck.reading import read
from rxcheck.verify import MATCH, verify

OUT = Path(__file__).resolve().parent.parent / "data" / "evaluation.json"


def photograph(package: Package, rng: random.Random) -> np.ndarray:
    picture = cv2.cvtColor(np.array(label(package)), cv2.COLOR_RGB2BGR)
    height, width = picture.shape[:2]
    pad = 90
    picture = cv2.copyMakeBorder(picture, pad, pad, pad, pad, cv2.BORDER_CONSTANT, value=(70, 90, 110))
    h, w = picture.shape[:2]
    corners = np.float32([[pad, pad], [pad + width, pad], [pad + width, pad + height], [pad, pad + height]])
    # Perspective and tilt.
    moved = corners + np.float32([[rng.uniform(-35, 35), rng.uniform(-35, 35)] for _ in range(4)])
    turn = cv2.getRotationMatrix2D((w / 2, h / 2), rng.uniform(-8, 8), 1)
    moved = cv2.transform(moved[None], turn)[0].astype(np.float32)
    picture = cv2.warpPerspective(
        picture, cv2.getPerspectiveTransform(corners, moved), (w, h), borderValue=(70, 90, 110)
    )
    size = rng.uniform(0.55, 1.0)
    picture = cv2.resize(picture, None, fx=size, fy=size, interpolation=cv2.INTER_AREA)
    picture = cv2.GaussianBlur(picture, (0, 0), rng.uniform(0.1, 1.6))
    noise = np.random.default_rng(rng.randrange(2**32)).normal(0, rng.uniform(0, 14), picture.shape)
    picture = np.clip(picture * rng.uniform(0.55, 1.15) + noise, 0, 255).astype(np.uint8)
    _, packed = cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, rng.randrange(35, 90)])
    return cv2.imdecode(packed, cv2.IMREAD_COLOR)


def lookalikes(order: Package) -> list[Package]:
    """Bottles that are easy to grab by mistake: another strength or form, or a similar name."""
    return [
        p
        for p in PACKAGES
        if (p.name == order.name and (p.strength, p.form) != (order.strength, order.form))
        or (p.name != order.name and p.name[:4] == order.name[:4])
    ]


def main(trials: int):
    rng = random.Random(7)
    counts = {"right": {"match": 0, "check": 0, "stop": 0}, "wrong": {"match": 0, "check": 0, "stop": 0}}
    for trial in range(trials):
        order = rng.choice(PACKAGES)
        wrong = lookalikes(order)
        right = trial % 2 == 0 or not wrong
        same = [
            p for p in PACKAGES if (p.name, p.strength, p.form) == (order.name, order.strength, order.form)
        ]
        bottle = rng.choice(same if right else wrong)
        verdict = verify(order, read(photograph(bottle, rng)))["verdict"]
        counts["right" if right else "wrong"][verdict] += 1
    total_right, total_wrong = sum(counts["right"].values()), sum(counts["wrong"].values())
    summary = {
        "trials": trials,
        "right_bottles": total_right,
        "right_passed": counts["right"][MATCH],
        "right_sent_to_hand_check": counts["right"]["check"],
        "right_stopped": counts["right"]["stop"],
        "wrong_bottles": total_wrong,
        "wrong_passed": counts["wrong"][MATCH],
        "wrong_stopped": counts["wrong"]["stop"],
        "wrong_sent_to_hand_check": counts["wrong"]["check"],
    }
    print(summary)
    OUT.write_text(json.dumps(summary, indent=1))


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 400)
