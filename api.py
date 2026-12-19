"""PostgreSQL audit log with separate submit and reviewer credentials."""

import json
import os
import secrets
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

import psycopg
from fastapi import FastAPI, Header, HTTPException
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field

from gate import check

app = FastAPI()
SCHEMA = """CREATE TABLE IF NOT EXISTS decisions(
 id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
 created_at timestamptz DEFAULT now(), subject text NOT NULL, record jsonb NOT NULL);
 CREATE TABLE IF NOT EXISTS reviews(
 decision bigint PRIMARY KEY REFERENCES decisions(id), reviewed_at timestamptz DEFAULT now(),
 reviewer text NOT NULL, reason text NOT NULL, verdict text NOT NULL);"""


def connect():
    return psycopg.connect(os.environ["DATABASE_URL"])


def identify(header, role):
    keys = json.loads(os.environ["LEDGER_KEYS"])
    if len(set(keys.values())) != len(keys):
        raise HTTPException(503, "Credentials must be distinct")
    for name, secret in keys.items():
        if (
            len(secret) >= 24
            and name.startswith(role + ":")
            and secrets.compare_digest(header, "Bearer " + secret)
        ):
            return name
    raise HTTPException(403)


class Submission(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    reports: list[str] = Field(min_length=1, max_length=10)
    metrics: dict


class Review(BaseModel):
    approve: bool
    reason: str = Field(min_length=8, max_length=500)


@app.post("/decisions")
def submit(data: Submission, authorization: str = Header()):
    actor = identify(authorization, "ci")
    config = json.loads(Path(os.environ["LEDGER_POLICY"]).read_text())
    try:
        record = check(
            config,
            [s.encode() for s in data.reports],
            data.metrics,
            datetime.now(timezone.utc).date(),
            float(os.environ["BASELINE_MS"]),
        )
    except (ValueError, KeyError, TypeError, ET.ParseError):
        raise HTTPException(422, "Invalid evidence")
    record["actor"] = actor
    with connect() as db:
        row = db.execute(
            "INSERT INTO decisions(subject,record) VALUES(%s,%s) RETURNING id",
            (data.subject, Jsonb(record)),
        ).fetchone()
        return {"id": row[0], "record": record}


@app.post("/decisions/{key}/review")
def review(key: int, data: Review, authorization: str = Header()):
    actor = identify(authorization, "reviewer")
    if len(data.reason.strip()) < 8:
        raise HTTPException(422)
    verdict = "APPROVE" if data.approve else "REJECT"
    with connect() as db:
        row = db.execute(
            """INSERT INTO reviews(decision,reviewer,reason,verdict)
            SELECT id,%s,%s,%s FROM decisions WHERE id=%s AND record->>'decision'='REVIEW'
            ON CONFLICT DO NOTHING RETURNING decision""",
            (actor, data.reason, verdict, key),
        ).fetchone()
        if not row:
            raise HTTPException(409, "Only unresolved reviews may be decided")
    return {"id": key, "verdict": verdict}


@app.get("/history")
def history(authorization: str = Header()):
    identify(authorization, "reviewer")
    with connect() as db:
        return db.execute("""SELECT id,created_at,subject,record,reviewer,reason,verdict,reviewed_at
            FROM decisions LEFT JOIN reviews ON id=decision ORDER BY id DESC LIMIT 100""").fetchall()


if __name__ == "__main__":
    with connect() as db:
        db.execute(SCHEMA)
