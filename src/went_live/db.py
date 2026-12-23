"""The launch table. One row for each deploy that may become a Launched deal."""
from __future__ import annotations

import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any

from pckit import clock

STATES = ("noticed", "not_live", "evidence_ready", "awaiting_approval", "launched", "rejected", "failed")
COLUMNS = ("id", "opportunity_id", "customer_account", "source", "stack_id", "region", "run_id", "noticed_utc",
           "live_utc", "state", "evidence_path", "evidence_sha256", "session_id", "approved_by", "approved_utc",
           "launched_utc", "note")

_SCHEMA = """
CREATE TABLE IF NOT EXISTS launches(
  id TEXT PRIMARY KEY, opportunity_id TEXT, customer_account TEXT, source TEXT, stack_id TEXT, region TEXT,
  run_id TEXT, noticed_utc TEXT, live_utc TEXT, state TEXT, evidence_path TEXT, evidence_sha256 TEXT,
  session_id TEXT, approved_by TEXT, approved_utc TEXT, launched_utc TEXT, note TEXT);
CREATE UNIQUE INDEX IF NOT EXISTS launch_one_deploy ON launches(opportunity_id, stack_id);
CREATE TABLE IF NOT EXISTS notes(
  rowid INTEGER PRIMARY KEY AUTOINCREMENT, launch_id TEXT, kind TEXT, utc TEXT, data_json TEXT);
"""


class Db:
    def __init__(self, data_dir: Path | str):
        self.path = Path(data_dir) / "wentlive.db"
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as db:
            db.executescript(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    # ---- launches
    def insert(self, opportunity_id: str, customer_account: str, source: str, stack_id: str, region: str,
               run_id: str) -> str:
        """Add a launch in state `noticed`. A repeat of the same opportunity and stack returns the first id."""
        with self._connect() as db:
            row = db.execute("SELECT id FROM launches WHERE opportunity_id=? AND stack_id=?",
                             (opportunity_id, stack_id)).fetchone()
            if row:
                return row["id"]
            launch_id = "wl-" + uuid.uuid4().hex[:10]
            db.execute("INSERT INTO launches(id, opportunity_id, customer_account, source, stack_id, region, run_id,"
                       " noticed_utc, state) VALUES (?,?,?,?,?,?,?,?,?)",
                       (launch_id, opportunity_id, customer_account, source, stack_id, region, run_id,
                        clock.utcnow().isoformat(), "noticed"))
            return launch_id

    def get(self, launch_id: str) -> dict:
        with self._connect() as db:
            row = db.execute("SELECT * FROM launches WHERE id=?", (launch_id,)).fetchone()
        if row is None:
            raise KeyError(launch_id)
        return dict(row)

    def update(self, launch_id: str, **fields: Any) -> None:
        for name in fields:
            if name not in COLUMNS or name == "id":
                raise ValueError(f"Unknown launch field {name!r}.")
        if "state" in fields and fields["state"] not in STATES:
            raise ValueError(f"Unknown state {fields['state']!r}. Use one of {STATES}.")
        names = ", ".join(f"{k}=?" for k in fields)
        with self._connect() as db:
            done = db.execute(f"UPDATE launches SET {names} WHERE id=?", (*fields.values(), launch_id))
            if done.rowcount == 0:
                raise KeyError(launch_id)

    def list(self, state: str | None = None) -> list[dict]:
        with self._connect() as db:
            if state:
                rows = db.execute("SELECT * FROM launches WHERE state=? ORDER BY noticed_utc, rowid", (state,))
            else:
                rows = db.execute("SELECT * FROM launches ORDER BY noticed_utc, rowid")
            return [dict(r) for r in rows.fetchall()]

    # ---- notes (history of a launch: plan, agent reply, refusal, receipt, follow ups)
    def add_note(self, launch_id: str, kind: str, data: Any) -> None:
        with self._connect() as db:
            db.execute("INSERT INTO notes(launch_id, kind, utc, data_json) VALUES (?,?,?,?)",
                       (launch_id, kind, clock.utcnow().isoformat(), json.dumps(data, default=str)))

    def notes(self, launch_id: str, kind: str | None = None) -> list[dict]:
        with self._connect() as db:
            if kind:
                rows = db.execute("SELECT * FROM notes WHERE launch_id=? AND kind=? ORDER BY rowid", (launch_id, kind))
            else:
                rows = db.execute("SELECT * FROM notes WHERE launch_id=? ORDER BY rowid", (launch_id,))
            return [{"kind": r["kind"], "utc": r["utc"], "data": json.loads(r["data_json"])} for r in rows.fetchall()]

    def last_note(self, launch_id: str, kind: str) -> dict | None:
        found = self.notes(launch_id, kind)
        return found[-1]["data"] if found else None


def parse_utc(text: str | None) -> datetime | None:
    return datetime.fromisoformat(text) if text else None
