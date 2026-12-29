import base64
import json
from contextlib import asynccontextmanager

import cv2
import numpy as np
from fastapi import FastAPI, HTTPException, Response, UploadFile
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from rxcheck import db
from rxcheck.bench import ORDERS, damaged_label, snapshot
from rxcheck.catalog import BY_DIGITS, ROOT
from rxcheck.reading import read
from rxcheck.verify import CHECK, STOP, verify

MAX_PHOTO = 8 * 1024 * 1024


@asynccontextmanager
async def lifespan(_: FastAPI):
    db.setup()
    yield


app = FastAPI(title="RxCheck", lifespan=lifespan)


def _order(number: int):
    for order in ORDERS:
        if order.id == number:
            return order
    raise HTTPException(404, "no such order")


def _jpeg(picture: np.ndarray) -> bytes:
    return cv2.imencode(".jpg", picture, [cv2.IMWRITE_JPEG_QUALITY, 80])[1].tobytes()


def _check(number: int, picture: np.ndarray) -> dict:
    order = _order(number)
    reading = read(picture)
    outcome = verify(order.package, reading)
    scan_id = db.add_scan(number, outcome["verdict"], outcome["reason"], outcome["ndc"])
    return {
        "scan_id": scan_id,
        **outcome,
        "reading": reading.as_dict(),
        "photo": "data:image/jpeg;base64," + base64.b64encode(_jpeg(picture)).decode(),
    }


@app.get("/api/orders")
def orders() -> list[dict]:
    done = db.filled()
    return [
        {
            "id": o.id,
            "patient": o.patient,
            "drug": o.package.name,
            "strength": f"{o.package.strength} {o.package.unit}",
            "form": o.package.form,
            "ndc": o.package.ndc,
            "quantity": o.quantity,
            "directions": o.directions,
            "signed_by": done.get(o.id),
            "shelf": [
                {
                    "ndc": ndc,
                    "damage": damage,
                    "name": BY_DIGITS[ndc].name,
                    "strength": f"{BY_DIGITS[ndc].strength} {BY_DIGITS[ndc].unit}",
                    "form": BY_DIGITS[ndc].form,
                }
                for ndc, damage in o.shelf
            ],
        }
        for o in ORDERS
    ]


@app.get("/api/label/{ndc}")
def label_image(ndc: str, damage: str = "") -> Response:
    if ndc not in BY_DIGITS:
        raise HTTPException(404, "unknown drug code")
    return Response(_jpeg(damaged_label(ndc, damage)), media_type="image/jpeg")


class Pick(BaseModel):
    ndc: str
    damage: str = ""


@app.post("/api/orders/{number}/scan")
def scan_shelf(number: int, pick: Pick) -> dict:
    if (pick.ndc, pick.damage) not in _order(number).shelf:
        raise HTTPException(404, "that bottle is not on this shelf")
    return _check(number, snapshot(damaged_label(pick.ndc, pick.damage), number))


@app.post("/api/orders/{number}/photo")
def scan_photo(number: int, photo: UploadFile) -> dict:
    data = photo.file.read(MAX_PHOTO + 1)
    if len(data) > MAX_PHOTO:
        raise HTTPException(413, "photo is too large")
    picture = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR) if data else None
    if picture is None or min(picture.shape[:2]) < 50 or max(picture.shape[:2]) > 8000:
        raise HTTPException(415, "not a usable photo")
    return _check(number, picture)


class Signature(BaseModel):
    initials: str = Field(pattern=r"^[A-Za-z]{2,4}$")
    note: str = Field(default="", max_length=200)


@app.post("/api/scans/{scan_id}/sign")
def sign(scan_id: int, signature: Signature) -> dict:
    scan = db.scan(scan_id)
    if not scan:
        raise HTTPException(404, "no such scan")
    if scan["verdict"] == STOP:
        raise HTTPException(409, "A stopped bottle cannot be signed off.")
    note = signature.note.strip()
    if scan["verdict"] == CHECK and not note:
        raise HTTPException(409, "Say what you checked by hand before signing.")
    if not db.sign(scan_id, signature.initials.upper(), note):
        raise HTTPException(409, "This order is already signed off.")
    return {"signed": True}


@app.get("/api/history")
def history() -> list[dict]:
    patients = {o.id: o.patient for o in ORDERS}
    return [{**row, "patient": patients.get(row["order_id"])} for row in db.history()]


@app.post("/api/reset")
def reset() -> dict:
    db.reset()
    return {"reset": True}


@app.get("/api/evaluation")
def evaluation() -> dict:
    return json.loads((ROOT / "data" / "evaluation.json").read_text())


WEB = ROOT / "web" / "dist"
if WEB.exists():
    app.mount("/", StaticFiles(directory=WEB, html=True))
