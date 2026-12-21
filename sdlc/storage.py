"""Saves projects to SQLite."""

import json
import sqlite3
from contextlib import closing
from pathlib import Path

from sdlc.state import ProjectState


class ProjectStore:
    def __init__(self, path: str | Path = "sdlc.db") -> None:
        self.path = Path(path)
        self._execute(
            "CREATE TABLE IF NOT EXISTS projects "
            "(name TEXT PRIMARY KEY, data TEXT NOT NULL)"
        )

    def save(self, state: ProjectState) -> None:
        self._execute(
            "INSERT INTO projects (name, data) VALUES (?, ?) "
            "ON CONFLICT(name) DO UPDATE SET data = excluded.data",
            (state.name, json.dumps(state.to_dict())),
        )

    def load(self, name: str) -> ProjectState | None:
        rows = self._execute("SELECT data FROM projects WHERE name = ?", (name,))
        return ProjectState.from_dict(json.loads(rows[0][0])) if rows else None

    def names(self) -> list[str]:
        rows = self._execute("SELECT name FROM projects ORDER BY name")
        return [name for (name,) in rows]

    def _execute(self, sql: str, parameters: tuple = ()) -> list[tuple]:
        with closing(sqlite3.connect(self.path)) as connection:
            with connection:  # commits, or rolls back on error
                return connection.execute(sql, parameters).fetchall()
