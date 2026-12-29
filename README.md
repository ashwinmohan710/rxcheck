# RxCheck

A pharmacy counter that checks the bottle in your hand against the prescription before it goes out.

**Portfolio demo with made-up patients. Not for clinical use.**

![A clonazepam bottle stopped on a clonidine prescription](docs/counter.png)

Pick a bottle off the shelf. The counter photographs the label, reads it two ways (the barcode and the print), and stamps it Match, Do not dispense or Check by hand. The shelves hold mistakes that are easy to make: sound-alike names, the wrong strength, the extended-release version, a torn barcode. You can also photograph a label with your phone camera.

## The rules

- Nothing is a match without a drug code. A readable drug name on its own is never enough.
- A barcode and a printed code that disagree never pass.
- A stopped bottle cannot be signed off. A hand check can, with a note saying what was checked. Both rules are also constraints in the database.
- Each prescription can be signed only once.

## How well it reads

600 trials, each a label that was tilted, warped, blurred, darkened, given noise and JPEG compression. Half the bottles were right and half were look-alikes.

| | Right bottles (300) | Wrong bottles (300) |
| --- | --- | --- |
| Match | 264 | 0 |
| Check by hand | 35 | 29 |
| Do not dispense | 1 | 271 |

These are generated labels, not photographs of real stock. Real labels vary far more in layout, curve around bottles and catch glare, so expect worse on them.

## Built with

Python, FastAPI, PostgreSQL, OpenCV, Tesseract and ZXing on the back end, TypeScript and React on the front. Drug names, strengths, makers and drug codes are a slice of the [openFDA National Drug Code Directory](https://open.fda.gov/apis/drug/ndc/): 1,318 bottle packages of 30 common tablets and capsules (`data/catalog.csv`).

## Run it

Needs Tesseract (`apt install tesseract-ocr` or `brew install tesseract`), the DejaVu fonts and PostgreSQL.

    docker compose up -d db
    python -m venv .venv && . .venv/bin/activate
    pip install -r requirements.txt
    (cd web && npm install && npm run build)
    DATABASE_URL=postgresql://postgres:postgres@localhost:5432/rxcheck uvicorn rxcheck.server:app

Open http://127.0.0.1:8000.

## Tests

With the database running:

    pip install -r requirements-dev.txt
    DATABASE_URL=postgresql://postgres:postgres@localhost:5432/rxcheck pytest
    ruff check .
    (cd web && npm test)

Rebuild the catalog with `python scripts/build_catalog.py drug-ndc-0001-of-0001.json` and rerun the photo trials with `python -m scripts.evaluate 600`.
