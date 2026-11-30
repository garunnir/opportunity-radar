"""SQLite 저장소: 공고 원본, 판단 결과, 알림 여부."""
from __future__ import annotations

import json
import sqlite3
from datetime import date, datetime
from pathlib import Path

from .models import Judgment, Notice

SCHEMA = """
CREATE TABLE IF NOT EXISTS notices (
    id          TEXT PRIMARY KEY,
    source      TEXT NOT NULL,
    category    TEXT NOT NULL,
    title       TEXT NOT NULL,
    url         TEXT,
    region      TEXT,
    org         TEXT,
    start_date  TEXT,
    end_date    TEXT,
    summary     TEXT,
    raw_json    TEXT,
    first_seen  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS judgments (
    notice_id      TEXT NOT NULL,
    judged_at      TEXT NOT NULL,
    score          INTEGER,
    eligible       TEXT,
    reason         TEXT,
    actions_json   TEXT,
    deadline       TEXT,
    prompt_version TEXT,
    PRIMARY KEY (notice_id, judged_at)
);
CREATE TABLE IF NOT EXISTS notified (
    notice_id    TEXT PRIMARY KEY,
    notified_at  TEXT NOT NULL
);
"""


def _d(s: str | None) -> date | None:
    return date.fromisoformat(s) if s else None


class Store:
    def __init__(self, path: str | Path):
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(str(path))
        self.conn.row_factory = sqlite3.Row
        self.conn.executescript(SCHEMA)

    def add_new(self, notices: list[Notice]) -> list[Notice]:
        """처음 보는 공고만 저장하고 돌려줍니다."""
        now = datetime.now().isoformat(timespec="seconds")
        new: list[Notice] = []
        for n in notices:
            cur = self.conn.execute(
                "INSERT OR IGNORE INTO notices VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
                (
                    n.id, n.source, n.category, n.title, n.url, n.region, n.org,
                    n.start_date.isoformat() if n.start_date else None,
                    n.end_date.isoformat() if n.end_date else None,
                    n.summary, json.dumps(n.raw, ensure_ascii=False), now,
                ),
            )
            if cur.rowcount:
                new.append(n)
        self.conn.commit()
        return new

    def get(self, notice_id: str) -> Notice | None:
        r = self.conn.execute("SELECT * FROM notices WHERE id=?", (notice_id,)).fetchone()
        if not r:
            return None
        return Notice(
            source=r["source"], external_id=r["id"].split(":", 1)[1],
            category=r["category"], title=r["title"], url=r["url"] or "",
            region=r["region"] or "", org=r["org"] or "",
            start_date=_d(r["start_date"]), end_date=_d(r["end_date"]),
            summary=r["summary"] or "", raw=json.loads(r["raw_json"] or "{}"),
        )

    def save_judgments(self, judgments: list[Judgment], prompt_version: str) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        self.conn.executemany(
            "INSERT OR REPLACE INTO judgments VALUES (?,?,?,?,?,?,?,?)",
            [
                (j.notice_id, now, j.score, j.eligible, j.reason,
                 json.dumps(j.actions, ensure_ascii=False), j.deadline, prompt_version)
                for j in judgments
            ],
        )
        self.conn.commit()

    def mark_notified(self, ids: list[str]) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        self.conn.executemany(
            "INSERT OR IGNORE INTO notified VALUES (?,?)", [(i, now) for i in ids]
        )
        self.conn.commit()

    def all_open(self, today: date | None = None) -> list[Notice]:
        """마감 전 공고 전체 (조건 변경 후 재판단용)."""
        today = today or date.today()
        rows = self.conn.execute(
            "SELECT id FROM notices WHERE end_date IS NULL OR end_date >= ?",
            (today.isoformat(),),
        ).fetchall()
        return [n for r in rows if (n := self.get(r["id"]))]
