"""Scans and pharmacist sign-offs, kept in PostgreSQL."""

import os

import psycopg
from psycopg.rows import dict_row

URL = os.environ.get("DATABASE_URL", "postgresql://postgres@localhost:5432/rxcheck")

SCHEMA = """
create table if not exists scans (
    id bigint generated always as identity primary key,
    order_id int not null,
    scanned_at timestamptz not null default now(),
    verdict text not null check (verdict in ('match', 'stop', 'check')),
    reason text not null,
    ndc text,
    signed_by text,
    note text,
    signed_at timestamptz,
    -- A stopped bottle can never carry a signature, whatever the application does.
    check (not (verdict = 'stop' and signed_by is not null)),
    check (not (verdict = 'check' and signed_by is not null and coalesce(note, '') = ''))
);
"""


def connect() -> psycopg.Connection:
    return psycopg.connect(URL, row_factory=dict_row, client_encoding="utf8")


def setup() -> None:
    with connect() as db:
        db.execute(SCHEMA)


def add_scan(order_id: int, verdict: str, reason: str, ndc: str | None) -> int:
    with connect() as db:
        row = db.execute(
            "insert into scans (order_id, verdict, reason, ndc) values (%s, %s, %s, %s) returning id",
            (order_id, verdict, reason, ndc),
        ).fetchone()
    return row["id"]


def scan(scan_id: int) -> dict | None:
    with connect() as db:
        return db.execute("select * from scans where id = %s", (scan_id,)).fetchone()


def sign(scan_id: int, initials: str, note: str) -> bool:
    """Sign once. Returns False if someone already signed it or the order is already filled."""
    with connect() as db:
        # Lock per order so two bottles for one order cannot both be signed at once.
        db.execute("select pg_advisory_xact_lock(order_id) from scans where id = %s", (scan_id,))
        done = db.execute(
            """update scans set signed_by = %s, note = %s, signed_at = now()
               where id = %s and signed_by is null and not exists (
                   select 1 from scans other
                   where other.order_id = scans.order_id and other.signed_by is not null
               )""",
            (initials, note, scan_id),
        )
        return done.rowcount == 1


def history(limit: int = 30) -> list[dict]:
    with connect() as db:
        return db.execute("select * from scans order by id desc limit %s", (limit,)).fetchall()


def filled() -> dict[int, str]:
    with connect() as db:
        rows = db.execute("select order_id, signed_by from scans where signed_by is not null").fetchall()
    return {row["order_id"]: row["signed_by"] for row in rows}


def reset() -> None:
    with connect() as db:
        db.execute("truncate scans restart identity")
