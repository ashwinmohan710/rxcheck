import pytest
from fastapi.testclient import TestClient

from rxcheck import db
from rxcheck.bench import ORDERS, damaged_label, find, snapshot
from rxcheck.labels import check_digit
from rxcheck.reading import Reading, parse_text, read
from rxcheck.server import app
from rxcheck.verify import verify

ORDER = find("hydroxyzine hydrochloride", "25")


def test_check_digit_matches_a_known_upc():
    assert check_digit("03600029145") == 2


def test_label_text_gives_code_name_and_strength():
    out = parse_text("NDC 0904-7378-40 Hydroxyzine Hydrochloride 25 mg Tablets".split())
    assert out == {
        "printed": "0904737840",
        "name": "hydroxyzine hydrochloride",
        "strength": "25",
        "unit": "mg",
    }


def test_nothing_passes_without_a_drug_code():
    reading = Reading(name=ORDER.name, strength="25", unit="mg")
    assert verify(ORDER, reading)["verdict"] == "check"


def test_disagreeing_codes_never_pass():
    off_by_one = ORDER.digits[:-1] + str((int(ORDER.digits[-1]) + 1) % 10)
    assert verify(ORDER, Reading(barcode=ORDER.digits, printed=off_by_one))["verdict"] == "check"
    assert verify(ORDER, Reading(barcode=ORDER.digits, printed="0000000000"))["verdict"] == "stop"


def test_a_sound_alike_drug_is_stopped():
    other = find("hydralazine hydrochloride", "25")
    out = verify(ORDER, read(snapshot(damaged_label(other.digits), 1)))
    assert out["verdict"] == "stop" and "hydralazine" in out["reason"]


def test_a_torn_barcode_falls_back_to_the_printed_code():
    reading = read(snapshot(damaged_label(ORDER.digits, "torn"), 1))
    assert reading.barcode is None and reading.printed == ORDER.digits


@pytest.fixture
def client():
    with TestClient(app) as client:
        db.reset()
        yield client


def scan(client, order, drug_name):
    for ndc, damage in order.shelf:
        out = client.post(f"/api/orders/{order.id}/scan", json={"ndc": ndc, "damage": damage}).json()
        if out["fields"] and out["fields"][0]["bottle"] == drug_name and not damage:
            return out
    raise AssertionError("bottle not found")


def test_only_a_safe_bottle_can_be_signed_and_only_once(client):
    order = ORDERS[0]
    wrong = scan(client, order, "hydralazine hydrochloride")
    assert client.post(f"/api/scans/{wrong['scan_id']}/sign", json={"initials": "am"}).status_code == 409
    right = client.post("/api/orders/1/scan", json={"ndc": order.package.digits, "damage": ""}).json()
    assert right["verdict"] == "match"
    assert client.post(f"/api/scans/{right['scan_id']}/sign", json={"initials": "am"}).status_code == 200
    assert client.post(f"/api/scans/{right['scan_id']}/sign", json={"initials": "jd"}).status_code == 409
    assert client.get("/api/orders").json()[0]["signed_by"] == "AM"


def test_the_database_itself_refuses_a_signature_on_a_stopped_bottle(client):
    scan_id = db.add_scan(1, "stop", "wrong drug", None)
    with pytest.raises(Exception, match="check constraint"), db.connect() as connection:
        connection.execute("update scans set signed_by = 'XX' where id = %s", (scan_id,))


def test_a_file_that_is_not_a_picture_is_refused(client):
    assert client.post("/api/orders/1/photo", files={"photo": ("a.txt", b"hello")}).status_code == 415
