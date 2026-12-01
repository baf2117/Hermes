"""Spec 003, T8: datos de las tareas recurrentes en el almacén (migración compatible, series y copias)."""
from __future__ import annotations

import sqlite3
import tempfile
import unittest
from pathlib import Path

from hermes.store import DAY_SECONDS, Store

NOW = 1_800_000_000

OLD_TASKS = """
CREATE TABLE tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    title TEXT NOT NULL,
    category TEXT NOT NULL,
    urgency TEXT NOT NULL CHECK (urgency IN ('baja', 'media', 'alta')),
    due_at INTEGER,
    status TEXT NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'done', 'cancelled')),
    notified_at INTEGER,
    repeat_minutes INTEGER,
    parent_id INTEGER REFERENCES tasks (id),
    source_text TEXT,
    created_at INTEGER NOT NULL,
    updated_at INTEGER NOT NULL,
    completed_at INTEGER,
    deadline_at INTEGER,
    deadline_notified_at INTEGER,
    kind TEXT NOT NULL DEFAULT 'task',
    deadline_warned INTEGER NOT NULL DEFAULT 0,
    deleted_at INTEGER,
    deleted_from TEXT
);
CREATE TABLE habits (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, remind_at TEXT, created_at INTEGER NOT NULL);
CREATE TABLE habit_log (habit_id INTEGER NOT NULL, day TEXT NOT NULL, PRIMARY KEY (habit_id, day));
CREATE TABLE bills (
    id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, amount REAL, currency TEXT NOT NULL,
    category TEXT NOT NULL, every_months INTEGER NOT NULL, day INTEGER NOT NULL, next_due TEXT NOT NULL,
    remind_days INTEGER NOT NULL, snooze TEXT, last_reminded TEXT, created_at INTEGER NOT NULL
);
"""

SERIES = dict(
    title="Regar las plantas", category="hogar", urgency="media", steps=["Llenar la jarra", "Regar"],
    kind="weekdays", every=1, weekdays="0,3", month_day=None, mode="fixed", remind_at="08:30",
    deadline_days=2, repeat_minutes=30, anchor="2026-12-01", next_on="2026-12-03", paused=0,
    last_copy_id=None, last_copy_on=None, last_closed_on=None,
)


def table_columns(store: Store, table: str) -> set[str]:
    return {row["name"] for row in store._conn.execute(f"PRAGMA table_info({table})")}


class MigrationTests(unittest.TestCase):
    """RNF-3: lo guardado hoy sigue funcionando sin cambios."""

    def setUp(self) -> None:
        self._dir = tempfile.TemporaryDirectory()
        self.addCleanup(self._dir.cleanup)
        self.path = Path(self._dir.name) / "old.db"
        conn = sqlite3.connect(self.path)
        conn.executescript(OLD_TASKS)
        conn.execute(
            "INSERT INTO tasks (title, category, urgency, due_at, repeat_minutes, created_at, updated_at)"
            " VALUES ('Pagar luz', 'finanzas', 'alta', ?, 15, ?, ?)", (NOW - 600, NOW - 1000, NOW - 1000),
        )
        conn.execute(
            "INSERT INTO tasks (title, category, urgency, parent_id, created_at, updated_at)"
            " VALUES ('Paso', 'finanzas', 'alta', 1, ?, ?)", (NOW - 1000, NOW - 1000),
        )
        conn.execute("INSERT INTO habits (title, remind_at, created_at) VALUES ('Leer', '21:00', ?)", (NOW,))
        conn.execute("INSERT INTO habit_log (habit_id, day) VALUES (1, '2026-11-30')")
        conn.execute(
            "INSERT INTO bills (name, amount, currency, category, every_months, day, next_due, remind_days, created_at)"
            " VALUES ('Internet', 300, 'GTQ', 'hogar', 1, 5, '2026-12-05', 3, ?)", (NOW,)
        )
        conn.commit()
        conn.close()

    def _open(self) -> Store:
        store = Store(self.path)
        self.addCleanup(store._conn.close)  # En Windows el archivo no se borra con la conexión abierta.
        return store

    def test_old_database_keeps_everything(self) -> None:
        store = self._open()
        task = store.get_task(1)
        self.assertEqual((task.title, task.urgency, task.due_at, task.repeat_minutes), ("Pagar luz", "alta", NOW - 600, 15))
        self.assertIsNone(task.series_id)
        self.assertFalse(task.all_day)
        self.assertEqual([s.title for s in store.subtasks(1)], ["Paso"])
        self.assertEqual(store.habits()[0]["title"], "Leer")
        self.assertEqual(store.habit_days(1), {"2026-11-30"})
        self.assertEqual(store.get_bill(1)["name"], "Internet")
        self.assertEqual(task.overdue_from, NOW - 600)

    def test_old_task_with_insist_keeps_notifying(self) -> None:
        store = self._open()
        self.assertEqual([t.id for t in store.due_unnotified(NOW)], [1])
        store.update_task(1, NOW, notified_at=NOW - 20 * 60)
        self.assertEqual([t.id for t in store.due_repeats(NOW)], [1])

    def test_new_schema_and_nothing_removed(self) -> None:
        store = self._open()
        columns = table_columns(store, "tasks")
        self.assertTrue({"series_id", "all_day", "repeat_minutes", "title", "deleted_from"} <= columns)
        self.assertTrue({"title", "kind", "every", "mode", "anchor", "paused", "last_closed_on"} <= table_columns(store, "series"))
        self.assertEqual(store.series_list(), [])

    def test_opening_twice_does_not_fail(self) -> None:
        self._open()
        again = self._open()
        self.assertEqual(again.get_task(1).title, "Pagar luz")
        self.assertEqual(again.series_list(), [])

    def test_memory_store_new_columns(self) -> None:
        store = Store(":memory:")
        task = store.add_task("Hola", "personal", "baja", None, "", NOW)
        self.assertIsNone(task.series_id)
        self.assertFalse(task.all_day)


class AllDayTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")
        self.midnight = NOW - NOW % DAY_SECONDS  # 00:00 de un día cualquiera (la zona no importa aquí)

    def _copy(self, **extra: object):
        task = self.store.add_task("Copia", "hogar", "media", self.midnight, "", NOW, **extra)
        return self.store.update_task(task.id, NOW, series_id=7, all_day=1)

    def test_update_sets_series_and_all_day(self) -> None:
        task = self._copy()
        self.assertEqual(task.series_id, 7)
        self.assertTrue(task.all_day)

    def test_all_day_overdue_from_is_end_of_its_day(self) -> None:
        task = self._copy()
        self.assertEqual(task.overdue_from, self.midnight + DAY_SECONDS - 1)

    def test_all_day_with_deadline_uses_deadline(self) -> None:
        task = self._copy(deadline_at=self.midnight + 3 * DAY_SECONDS)
        self.assertEqual(task.overdue_from, self.midnight + 3 * DAY_SECONDS)

    def test_all_day_not_in_due_unnotified(self) -> None:
        task = self._copy()
        self.assertEqual(self.store.due_unnotified(self.midnight + 5 * DAY_SECONDS), [])
        self.store.update_task(task.id, NOW, all_day=0)
        self.assertEqual([t.id for t in self.store.due_unnotified(self.midnight + 5 * DAY_SECONDS)], [task.id])

    def test_changing_due_at_clears_all_day(self) -> None:
        task = self._copy()
        moved = self.store.update_task(task.id, NOW, due_at=self.midnight + DAY_SECONDS + 9 * 3600)
        self.assertFalse(moved.all_day)
        self.assertEqual(moved.series_id, 7)

    def test_changing_due_at_keeps_all_day_if_stated(self) -> None:
        task = self._copy()
        moved = self.store.update_task(task.id, NOW, due_at=self.midnight + DAY_SECONDS, all_day=1)
        self.assertTrue(moved.all_day)

    def test_other_changes_keep_all_day(self) -> None:
        task = self._copy()
        self.assertTrue(self.store.update_task(task.id, NOW, title="Otro").all_day)

    def test_series_id_can_be_cleared(self) -> None:
        task = self._copy()
        self.assertIsNone(self.store.update_task(task.id, NOW, series_id=None).series_id)

    def test_normal_task_overdue_from_unchanged(self) -> None:
        task = self.store.add_task("X", "personal", "baja", NOW, "", NOW)
        self.assertEqual(task.overdue_from, NOW)


class SeriesTests(unittest.TestCase):
    def setUp(self) -> None:
        self.store = Store(":memory:")

    def test_add_and_get_all_fields(self) -> None:
        created = self.store.add_series(NOW, **SERIES)
        got = self.store.get_series(created["id"])
        for key, value in SERIES.items():
            self.assertEqual(got[key], value, key)
        self.assertEqual(got["steps"], ["Llenar la jarra", "Regar"])
        self.assertEqual((got["created_at"], got["updated_at"]), (NOW, NOW))
        raw = self.store._conn.execute("SELECT steps FROM series").fetchone()["steps"]
        self.assertEqual(raw, '["Llenar la jarra", "Regar"]')

    def test_defaults(self) -> None:
        data = dict(title="X", category="personal", urgency="baja", kind="days", every=2, mode="completion", anchor="2026-12-01")
        got = self.store.add_series(NOW, **data)
        self.assertEqual(got["steps"], [])
        self.assertEqual(got["paused"], 0)
        self.assertIsNone(got["remind_at"])
        self.assertIsNone(got["next_on"])

    def test_get_missing(self) -> None:
        self.assertIsNone(self.store.get_series(99))

    def test_series_list_in_order(self) -> None:
        a = self.store.add_series(NOW, **SERIES)
        b = self.store.add_series(NOW, **{**SERIES, "title": "Otra"})
        self.assertEqual([s["id"] for s in self.store.series_list()], [a["id"], b["id"]])

    def test_update_series(self) -> None:
        created = self.store.add_series(NOW, **SERIES)
        updated = self.store.update_series(created["id"], NOW + 5, paused=1, next_on="2026-12-10", steps=["Solo uno"])
        self.assertEqual((updated["paused"], updated["next_on"], updated["steps"]), (1, "2026-12-10", ["Solo uno"]))
        self.assertEqual((updated["updated_at"], updated["created_at"]), (NOW + 5, NOW))
        self.assertEqual(updated["title"], SERIES["title"])
        self.assertIsNone(self.store.update_series(99, NOW, paused=1))

    def test_update_series_rejects_unknown_field(self) -> None:
        created = self.store.add_series(NOW, **SERIES)
        with self.assertRaises(ValueError):
            self.store.update_series(created["id"], NOW, id=5)

    def test_delete_series_unlinks_copies(self) -> None:
        created = self.store.add_series(NOW, **SERIES)
        other = self.store.add_series(NOW, **{**SERIES, "title": "Otra"})
        copy = self.store.add_task("Copia", "hogar", "media", None, "", NOW)
        keep = self.store.add_task("Otra copia", "hogar", "media", None, "", NOW)
        self.store.update_task(copy.id, NOW, series_id=created["id"], all_day=1)
        self.store.update_task(keep.id, NOW, series_id=other["id"])
        self.store.set_status(copy.id, "done", NOW)
        self.assertTrue(self.store.delete_series(created["id"]))
        self.assertIsNone(self.store.get_series(created["id"]))
        self.assertIsNone(self.store.get_task(copy.id).series_id)
        self.assertEqual(self.store.get_task(copy.id).status, "done")
        self.assertEqual(self.store.get_task(keep.id).series_id, other["id"])
        self.assertFalse(self.store.delete_series(created["id"]))

    def test_delete_series_is_atomic(self) -> None:
        created = self.store.add_series(NOW, **SERIES)
        copy = self.store.add_task("Copia", "hogar", "media", None, "", NOW)
        self.store.update_task(copy.id, NOW, series_id=created["id"])
        self.store._conn.execute("CREATE TRIGGER no_delete BEFORE DELETE ON series BEGIN SELECT RAISE(ABORT, 'no'); END")
        with self.assertRaises(sqlite3.DatabaseError):
            self.store.delete_series(created["id"])
        self.assertEqual(self.store.get_task(copy.id).series_id, created["id"])
        self.assertIsNotNone(self.store.get_series(created["id"]))


class ScopeCategoryTests(unittest.TestCase):
    def test_none_outside_scope(self) -> None:
        self.assertIsNone(Store(":memory:").scope_category())

    def test_returns_scope_category(self) -> None:
        store = Store(":memory:")
        with store.new_tasks("trabajo"):
            self.assertEqual(store.scope_category(), "trabajo")
        self.assertIsNone(store.scope_category())

    def test_scope_without_category(self) -> None:
        store = Store(":memory:")
        with store.new_tasks():
            self.assertIsNone(store.scope_category())


if __name__ == "__main__":
    unittest.main()
