"""Decide whether the bottle in hand is what the order asks for.

The rule that matters: never say "match" unless a drug code was read and nothing else on
the label argues with it. When in doubt, send it back to a person.
"""

from rxcheck.catalog import BY_DIGITS, Package
from rxcheck.reading import Reading

MATCH, STOP, CHECK = "match", "stop", "check"


def verify(order: Package, reading: Reading) -> dict:
    def result(verdict: str, reason: str, found: Package | None = None) -> dict:
        fields = []
        if found:
            for label, want, got in (
                ("Drug", order.name, found.name),
                ("Strength", f"{order.strength} {order.unit}", f"{found.strength} {found.unit}"),
                ("Form", order.form, found.form),
            ):
                fields.append({"label": label, "ordered": want, "bottle": got, "same": want == got})
        return {"verdict": verdict, "reason": reason, "ndc": found.ndc if found else None, "fields": fields}

    if reading.barcode and reading.printed and reading.barcode != reading.printed:
        found = BY_DIGITS.get(reading.barcode)
        one_off = sum(a != b for a, b in zip(reading.barcode, reading.printed, strict=True)) == 1
        ordered = (order.name, order.strength, order.unit, order.form)
        # A single differing digit is usually the camera, so a person looks. It never passes by itself.
        if one_off and found and (found.name, found.strength, found.unit, found.form) == ordered:
            return result(
                CHECK, "One digit of the printed code differs from the barcode. Compare them.", found
            )
        return result(STOP, "The barcode and the printed drug code do not agree.")
    digits = reading.barcode or reading.printed
    if not digits:
        return result(CHECK, "No drug code could be read. Hold it flat and try again, or check it by hand.")
    found = BY_DIGITS.get(digits)
    if not found:
        return result(CHECK, "That drug code is not in this demo's catalog.")
    if found.name != order.name:
        return result(STOP, f"Wrong drug. This is {found.name}.", found)
    if (found.strength, found.unit) != (order.strength, order.unit):
        return result(STOP, f"Wrong strength. This is {found.strength} {found.unit}.", found)
    if found.form != order.form:
        return result(STOP, f"Wrong form. This is a {found.form}.", found)
    if reading.name and reading.name != found.name:
        return result(CHECK, "The printed name does not agree with the drug code.", found)
    if reading.strength and (reading.strength, reading.unit) != (found.strength, found.unit):
        return result(CHECK, "The printed strength does not agree with the drug code.", found)
    how = "barcode and print agree" if reading.barcode and reading.printed else "drug code read once"
    maker = "" if found.ndc == order.ndc else " Different package from the one on the order, same medicine."
    return result(MATCH, f"Drug, strength and form are right, {how}.{maker}", found)
