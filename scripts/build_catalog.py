"""Cut the openFDA drug code directory down to the common tablets and capsules used here.

    python scripts/build_catalog.py drug-ndc-0001-of-0001.json

The download is at https://open.fda.gov/apis/drug/ndc/download/.
"""

import csv
import json
import re
import sys
from pathlib import Path

# Common generics, deliberately including names that get mistaken for each other.
NAMES = """
hydroxyzine hydrochloride|hydralazine hydrochloride|prednisone|prednisolone|clonidine hydrochloride|clonazepam
metformin hydrochloride|metronidazole|bupropion hydrochloride|buspirone hydrochloride|tramadol hydrochloride
trazodone hydrochloride|amlodipine besylate|amiloride hydrochloride|lamotrigine|lamivudine|glipizide|glyburide
lisinopril|atorvastatin calcium|simvastatin|sertraline hydrochloride|omeprazole|gabapentin|losartan potassium
metoprolol succinate|metoprolol tartrate|levothyroxine sodium|furosemide|amoxicillin|cetirizine hydrochloride
""".replace("\n", "|").split("|")

FORMS = {
    "TABLET": "tablet",
    "TABLET, FILM COATED": "tablet",
    "TABLET, COATED": "tablet",
    "TABLET, EXTENDED RELEASE": "extended-release tablet",
    "TABLET, FILM COATED, EXTENDED RELEASE": "extended-release tablet",
    "CAPSULE": "capsule",
    "CAPSULE, EXTENDED RELEASE": "extended-release capsule",
    "TABLET, DELAYED RELEASE": "delayed-release tablet",
    "CAPSULE, DELAYED RELEASE": "delayed-release capsule",
}
PER_PRODUCT = 8
OUT = Path(__file__).resolve().parent.parent / "data" / "catalog.csv"


def main(source: Path):
    wanted = {name.strip() for name in NAMES if name.strip()}
    rows, seen, per_product = [], {}, {}
    for drug in sorted(json.loads(source.read_text())["results"], key=lambda d: d["product_ndc"]):
        name = drug.get("generic_name", "").strip().lower()
        form = FORMS.get(drug.get("dosage_form", ""))
        ingredients = drug.get("active_ingredients", [])
        if name not in wanted or not form or drug.get("product_type") != "HUMAN PRESCRIPTION DRUG":
            continue
        if len(ingredients) != 1:
            continue
        strength = re.fullmatch(r"([\d.]+) (mg|ug)/1", ingredients[0].get("strength", ""))
        if not strength:
            continue
        unit = {"mg": "mg", "ug": "mcg"}[strength[2]]
        for package in drug.get("packaging", []):
            count = re.match(r"(\d+) [A-Z].* in 1 BOTTLE", package.get("description", ""))
            code = package.get("package_ndc", "")
            digits = code.replace("-", "")
            key = (name, strength[1], form)
            if (
                not count
                or len(digits) != 10
                or package.get("sample")
                or per_product.get(key, 0) >= PER_PRODUCT
            ):
                continue
            seen[digits] = seen.get(digits, 0) + 1
            per_product[key] = per_product.get(key, 0) + 1
            rows.append([code, name, f"{float(strength[1]):g}", unit, form, count[1], drug["labeler_name"]])
    # A barcode holds the ten digits without dashes, so drop any that two packages share.
    rows = [row for row in rows if seen[row[0].replace("-", "")] == 1]
    with OUT.open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["ndc", "name", "strength", "unit", "form", "count", "labeler"])
        writer.writerows(rows)
    print(len(rows), "packages,", len({r[1] for r in rows}), "drugs")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
