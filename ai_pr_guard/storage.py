from __future__ import annotations

import json
import sqlite3
import time
from dataclasses import dataclass
from typing import Any, Iterable, Optional


SCHEMA = """
PRAGMA journal_mode=WAL;

CREATE TABLE IF NOT EXISTS reviews (
  id INTEGER PRIMARY KEY AUTOINCREMENT,
  repo_full_name TEXT NOT NULL,
  pr_number INTEGER NOT NULL,
  created_at INTEGER NOT NULL,
  comment_id INTEGER,
  findings_json TEXT,
  UNIQUE(repo_full_name, pr_number)
);

CREATE TABLE IF NOT EXISTS style_rules (
  rule TEXT PRIMARY KEY,
  accepted_count INTEGER NOT NULL DEFAULT 0,
  rejected_count INTEGER NOT NULL DEFAULT 0,
  updated_at INTEGER NOT NULL
);
"""


@dataclass(frozen=True)
class ReviewRecord:
    repo_full_name: str
    pr_number: int
    comment_id: Optional[int]
    findings: dict


@dataclass(frozen=True)
class ReviewListItem:
    repo_full_name: str
    pr_number: int
    created_at: int
    comment_id: Optional[int]
    findings: dict[str, Any]


@dataclass(frozen=True)
class StyleRuleRow:
    rule: str
    accepted_count: int
    rejected_count: int
    updated_at: int


def init_db(db_path: str) -> None:
    with sqlite3.connect(db_path) as con:
        con.executescript(SCHEMA)


def upsert_review(db_path: str, repo_full_name: str, pr_number: int, comment_id: Optional[int], findings: dict) -> None:
    now = int(time.time())
    with sqlite3.connect(db_path) as con:
        con.executescript(SCHEMA)
        con.execute(
            """
            INSERT INTO reviews (repo_full_name, pr_number, created_at, comment_id, findings_json)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(repo_full_name, pr_number)
            DO UPDATE SET
              created_at=excluded.created_at,
              comment_id=excluded.comment_id,
              findings_json=excluded.findings_json
            """,
            (repo_full_name, pr_number, now, comment_id, json.dumps(findings)),
        )


def get_review(db_path: str, repo_full_name: str, pr_number: int) -> Optional[ReviewRecord]:
    with sqlite3.connect(db_path) as con:
        con.executescript(SCHEMA)
        row = con.execute(
            "SELECT comment_id, findings_json FROM reviews WHERE repo_full_name=? AND pr_number=?",
            (repo_full_name, pr_number),
        ).fetchone()
    if not row:
        return None
    comment_id, findings_json = row
    findings = {}
    if findings_json:
        try:
            findings = json.loads(findings_json)
        except Exception:
            findings = {}
    return ReviewRecord(repo_full_name=repo_full_name, pr_number=pr_number, comment_id=comment_id, findings=findings)


def apply_style_feedback(db_path: str, accepted_rules: Iterable[str] = (), rejected_rules: Iterable[str] = ()) -> None:
    now = int(time.time())
    with sqlite3.connect(db_path) as con:
        con.executescript(SCHEMA)
        for r in accepted_rules:
            con.execute(
                """
                INSERT INTO style_rules(rule, accepted_count, rejected_count, updated_at)
                VALUES(?, 1, 0, ?)
                ON CONFLICT(rule) DO UPDATE SET accepted_count=accepted_count+1, updated_at=excluded.updated_at
                """,
                (r.strip(), now),
            )
        for r in rejected_rules:
            con.execute(
                """
                INSERT INTO style_rules(rule, accepted_count, rejected_count, updated_at)
                VALUES(?, 0, 1, ?)
                ON CONFLICT(rule) DO UPDATE SET rejected_count=rejected_count+1, updated_at=excluded.updated_at
                """,
                (r.strip(), now),
            )


def get_style_notes(db_path: str, limit: int = 12) -> list[str]:
    with sqlite3.connect(db_path) as con:
        con.executescript(SCHEMA)
        rows = con.execute(
            """
            SELECT rule, accepted_count, rejected_count
            FROM style_rules
            ORDER BY (accepted_count - rejected_count) DESC, accepted_count DESC, updated_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    notes: list[str] = []
    for rule, a, r in rows:
        if not rule:
            continue
        score = int(a) - int(r)
        notes.append(f"{rule} (score {score})")
    return notes


def list_recent_reviews(db_path: str, repo_full_name: str, limit: int = 50) -> list[ReviewListItem]:
    with sqlite3.connect(db_path) as con:
        con.executescript(SCHEMA)
        rows = con.execute(
            """
            SELECT pr_number, created_at, comment_id, findings_json
            FROM reviews
            WHERE repo_full_name=?
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (repo_full_name, limit),
        ).fetchall()
    out: list[ReviewListItem] = []
    for pr_number, created_at, comment_id, findings_json in rows:
        findings: dict[str, Any] = {}
        if findings_json:
            try:
                findings = json.loads(findings_json)
            except Exception:
                findings = {}
        out.append(
            ReviewListItem(
                repo_full_name=repo_full_name,
                pr_number=int(pr_number),
                created_at=int(created_at),
                comment_id=comment_id,
                findings=findings,
            )
        )
    return out


def list_style_rules(db_path: str, limit: int = 50) -> list[StyleRuleRow]:
    with sqlite3.connect(db_path) as con:
        con.executescript(SCHEMA)
        rows = con.execute(
            """
            SELECT rule, accepted_count, rejected_count, updated_at
            FROM style_rules
            ORDER BY (accepted_count - rejected_count) DESC, accepted_count DESC, updated_at DESC
            LIMIT ?
            """,
            (limit,),
        ).fetchall()
    return [
        StyleRuleRow(
            rule=str(rule),
            accepted_count=int(accepted_count),
            rejected_count=int(rejected_count),
            updated_at=int(updated_at),
        )
        for rule, accepted_count, rejected_count, updated_at in rows
    ]
