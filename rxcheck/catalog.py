"""The slice of the openFDA drug code directory the demo knows about."""

import csv
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


@dataclass(frozen=True)
class Package:
    ndc: str
    name: str
    strength: str
    unit: str
    form: str
    count: str
    labeler: str

    @property
    def digits(self) -> str:
        return self.ndc.replace("-", "")

    @property
    def describe(self) -> str:
        return f"{self.name} {self.strength} {self.unit} {self.form}"


with (ROOT / "data" / "catalog.csv").open() as handle:
    PACKAGES = [Package(**row) for row in csv.DictReader(handle)]
BY_DIGITS = {p.digits: p for p in PACKAGES}
NAMES = sorted({p.name for p in PACKAGES})
