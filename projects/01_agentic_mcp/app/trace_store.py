from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any


class TraceStore:
    def __init__(self, db_path: str | Path = ":memory:") -> None:
        self.db_path = str(db_path)
        self._conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self._init_schema()

    def _init_schema(self) -> None:
        with self._conn:
            self._conn.execute(
                """
                CREATE TABLE IF NOT EXISTS traces (
                    trace_id TEXT PRIMARY KEY,
                    session_id TEXT NOT NULL,
                    youtube_url TEXT NOT NULL,
                    status TEXT NOT NULL,
                    decisions_json TEXT NOT NULL,
                    summary TEXT
                )
                """
            )

    def save_trace(
        self,
        *,
        trace_id: str,
        session_id: str,
        youtube_url: str,
        status: str,
        decisions: list[dict[str, Any]],
        summary: str | None = None,
    ) -> None:
        with self._conn:
            self._conn.execute(
                """
                INSERT OR REPLACE INTO traces
                    (trace_id, session_id, youtube_url, status, decisions_json, summary)
                VALUES (?, ?, ?, ?, ?, ?)
                """,
                (
                    trace_id,
                    session_id,
                    youtube_url,
                    status,
                    json.dumps(decisions),
                    summary,
                ),
            )

    def get_trace(self, trace_id: str) -> dict[str, Any] | None:
        row = self._conn.execute(
            """
            SELECT trace_id, session_id, youtube_url, status, decisions_json, summary
            FROM traces
            WHERE trace_id = ?
            """,
            (trace_id,),
        ).fetchone()
        if not row:
            return None
        return {
            "trace_id": row[0],
            "session_id": row[1],
            "youtube_url": row[2],
            "status": row[3],
            "decisions": json.loads(row[4]),
            "summary": row[5],
        }
