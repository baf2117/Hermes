"""Spec 003, T8: datos de las tareas recurrentes en el almacén (migración compatible, series y copias)."""
from __future__ import annotations

import json
import sqlite3
import tempfile
import unittest
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

from hermes.assistant import Assistant, Reply
from hermes.config import DEFAULT_CATEGORIES, Config
from hermes.extras import QUIET_KEY
from hermes.llm import INTENT_SCHEMA, build_intent_prompt
from hermes.recurrence import FormError
from hermes.recurring import Recurring
from hermes.scheduler import SUMMARY_TIME_KEY, Scheduler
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


# --- T11: núcleo de Recurring (crear, aparecer, cerrar, reabrir y marca) ------------------------

TZ = timezone(timedelta(hours=-6))


def intent(name: str = "create_task", **fields):
    data = dict.fromkeys(
        ("title", "date", "time", "relative_minutes", "category", "urgency", "task_id", "repeat_minutes", "subtasks")
    )
    data.update(intent=name, **fields)
    return data


class FakeLLM:
    def __init__(self) -> None:
        self.next = None

    def interpret(self, *_):
        return self.next

    def reply(self, *_):
        return "hola"


class CoreHarness(unittest.TestCase):
    """Asistente con los ganchos de `Recurring` conectados como lo hará `__main__.py` (modelo falso, reloj fijo)."""

    def setUp(self) -> None:
        self.moment = datetime(2026, 11, 10, 10, 0, tzinfo=TZ)  # martes
        self.config = Config(
            telegram_token="x", allowed_chat_id=1, ollama_url="", ollama_model="", db_path=":memory:",
            log_path="", summary_time=time(7, 30), default_task_time=time(9, 0), categories=DEFAULT_CATEGORIES,
            evening_time=None, weekly_time=None,
        )
        self.store = Store(":memory:")
        self.llm = FakeLLM()
        self.assistant = Assistant(self.store, self.llm, self.config, now=lambda: self.moment)
        self.recurring = Recurring(self.store, self.assistant, self.config, lambda: self.moment, Reply)
        self.assistant.create_hooks.append(self.recurring.create_hook)
        self.assistant.finish_hooks.append(self.recurring.on_closed)
        self.assistant.task_mark = self.recurring.task_mark

    def say(self, text: str, channel: str = "telegram", **fields) -> Reply:
        self.llm.next = intent(**fields)
        return self.assistant.handle_text(text, channel=channel)

    def make(self, phrase: str = "cada 5 días regar las plantas", **fields) -> dict:
        self.say(phrase, **{"title": "Regar las plantas", **fields})
        return self.series()

    def switch(self, **values) -> None:
        for name, value in values.items():
            object.__setattr__(self.config, name, value)

    def at(self, hour: int, minute: int = 0, day: int = 10) -> None:
        self.moment = datetime(2026, 11, day, hour, minute, tzinfo=TZ)

    def series(self) -> dict:
        found = self.store.series_list()
        self.assertEqual(len(found), 1)
        return found[0]

    def active(self, series_id: int) -> list:
        return [t for t in self.store.pending_tasks() if t.series_id == series_id and t.parent_id is None]

    def ts(self, day: int, hour: int = 0, minute: int = 0) -> int:
        return int(datetime(2026, 11, day, hour, minute, tzinfo=TZ).timestamp())


class CreateFromPhraseTests(CoreHarness):
    def test_every_5_days_creates_series_and_first_copy_today(self) -> None:
        reply = self.say("cada 5 días regar las plantas", title="Regar las plantas", category="casa")
        series = self.series()
        self.assertEqual((series["kind"], series["every"], series["mode"]), ("days", 5, "completion"))
        self.assertEqual((series["anchor"], series["category"], series["urgency"]), ("2026-11-10", "casa", "media"))
        self.assertEqual(len(self.store.pending_tasks()), 1)
        copy = self.store.pending_tasks()[0]
        self.assertEqual((copy.title, copy.series_id, copy.all_day), ("Regar las plantas", series["id"], 1))
        self.assertEqual(copy.due_at, self.ts(10))
        self.assertEqual((series["last_copy_id"], series["last_copy_on"], series["next_on"]), (copy.id, "2026-11-10", None))
        self.assertEqual(
            reply.text,
            "🔁 Listo, nueva recurrente: Regar las plantas\n"
            "cada 5 días · desde que se completa\n"
            "Primera: hoy (ya está en tus pendientes).",
        )
        self.assertFalse(reply.awaits_answer)

    def test_every_monday_said_on_tuesday_waits_for_monday(self) -> None:
        reply = self.say("cada lunes sacar la basura", title="Sacar la basura")
        series = self.series()
        self.assertEqual((series["kind"], series["weekdays"], series["mode"]), ("weekdays", "0", "fixed"))
        self.assertEqual(series["next_on"], "2026-11-16")
        self.assertEqual(self.store.pending_tasks(), [])
        self.assertIn("cada lunes · fecha fija", reply.text)
        self.assertIn("Primera: lun 16 nov.", reply.text)

    def test_every_monday_said_on_monday_creates_copy_today(self) -> None:
        self.at(10, day=9)
        reply = self.say("cada lunes sacar la basura", title="Sacar la basura")
        self.assertEqual(len(self.active(self.series()["id"])), 1)
        self.assertIn("Primera: hoy", reply.text)

    def test_steps_time_deadline_and_insist_go_to_template_and_copy(self) -> None:
        self.say(
            "todos los días a las 8 de la noche tomar la medicina vence 2 días después y repítemelo cada 30 minutos",
            title="Tomar la medicina", time="20:00", subtasks=["Servir agua", "Tomarla"], category="salud",
            urgency="alta",
        )
        series = self.series()
        self.assertEqual((series["kind"], series["every"]), ("days", 1))
        self.assertEqual(
            (series["remind_at"], series["deadline_days"], series["repeat_minutes"], series["urgency"]),
            ("20:00", 2, 30, "alta"),
        )
        self.assertEqual(series["steps"], ["Servir agua", "Tomarla"])
        copy = self.active(series["id"])[0]
        self.assertEqual((copy.due_at, copy.all_day, copy.repeat_minutes), (self.ts(10, 20), 0, 30))
        self.assertEqual(copy.deadline_at, self.ts(12, 23, 59))
        self.assertEqual([s.title for s in self.store.subtasks(copy.id, "pending")], ["Servir agua", "Tomarla"])

    def test_insist_from_the_model_is_kept(self) -> None:
        self.say("todos los días tomar agua", title="Tomar agua", repeat_minutes=60)
        self.assertEqual(self.series()["repeat_minutes"], 60)

    def test_title_loses_the_periodicity_the_model_left_in(self) -> None:
        self.say("cada 5 días regar las plantas", title="cada 5 días regar las plantas")
        self.assertEqual(self.series()["title"], "Regar las plantas")

    def test_title_falls_back_to_the_phrase_without_periodicity(self) -> None:
        self.say("cada 5 días regar las plantas")
        self.assertEqual(self.series()["title"], "Regar las plantas")

    def test_forced_fixed_mode(self) -> None:
        self.say("cada 5 días aunque se me pase regar las plantas", title="Regar las plantas")
        self.assertEqual(self.series()["mode"], "fixed")

    def test_monthly_without_day_uses_creation_day(self) -> None:
        reply = self.say("cada 3 meses cambiar el filtro", title="Cambiar el filtro")
        series = self.series()
        self.assertEqual((series["kind"], series["every"], series["month_day"]), ("monthday", 3, 10))
        self.assertIn("Primera: hoy", reply.text)

    def test_every_hour_and_every_30_minutes_stay_insist(self) -> None:
        self.say("cada hora revisar el horno", title="Revisar el horno", repeat_minutes=60)
        self.say("cada 30 minutos revisar la sopa", title="Revisar la sopa")
        self.assertEqual(self.store.series_list(), [])
        self.assertEqual(sorted(t.repeat_minutes for t in self.store.pending_tasks()), [30, 60])

    def test_habit_phrase_stays_a_habit(self) -> None:
        reply = self.assistant.handle_text("nuevo hábito: tomar agua todos los días")
        self.assertIn("🌱 Hábito creado", reply.text)
        self.assertEqual(len(self.store.habits()), 1)
        self.assertEqual((self.store.series_list(), self.store.pending_tasks()), ([], []))

    def test_out_of_limits_creates_nothing(self) -> None:
        for phrase in ("cada 400 días regar", "cada 0 días regar", "cada 60 semanas regar", "cada 13 meses regar",
                       "el 35 de cada mes pagar la luz", "todos los días regar vence 31 días después"):
            reply = self.say(phrase, title="Regar")
            self.assertTrue(reply.text.startswith("No creé nada"), phrase)
        self.assertEqual((self.store.series_list(), self.store.pending_tasks()), ([], []))

    def test_twice_a_week_asks_the_days(self) -> None:
        reply = self.say("dos veces por semana hacer yoga", channel="page", title="Hacer yoga")
        self.assertTrue(reply.awaits_answer)
        self.assertEqual(reply.text, "¿Qué días de la semana? Por ejemplo: «martes y viernes».")
        self.assertEqual((self.store.series_list(), self.store.pending_tasks()), ([], []))
        question = json.loads(self.store.kv_get("recurring_question"))
        self.assertEqual((question["channel"], question["kind"]), ("page", "days"))
        self.assertEqual(question["expires"], int(self.moment.timestamp()) + 120)
        self.assertEqual(question["draft"]["source"], "dos veces por semana hacer yoga")

    def test_twice_a_week_with_days_is_a_series(self) -> None:
        self.say("dos veces por semana martes y viernes hacer yoga", title="Hacer yoga")
        self.assertEqual((self.series()["weekdays"], self.series()["every"]), ("1,4", 1))

    def test_card_scope_sets_the_category(self) -> None:
        with self.store.new_tasks("casa"):
            self.say("cada lunes sacar la basura", title="Sacar la basura", category="trabajo")
        self.assertEqual(self.series()["category"], "casa")

    def test_unknown_category_is_personal(self) -> None:
        self.say("cada lunes sacar la basura", title="Sacar la basura", category="inventada")
        self.assertEqual(self.series()["category"], "personal")

    def test_switch_off_creates_a_normal_task(self) -> None:
        self.switch(recurring_enabled=False)
        reply = self.say("cada 5 días regar las plantas", title="Regar las plantas")
        self.assertEqual(self.store.series_list(), [])
        self.assertIn("Listo, la anoté", reply.text)
        self.assertIsNone(self.store.pending_tasks()[0].series_id)


class AppearTests(CoreHarness):
    def test_never_two_active_copies(self) -> None:
        series = self.make()
        self.assertIsNone(self.recurring.appear(self.store.get_series(series["id"]), date(2026, 11, 11), False))
        self.assertEqual(len(self.active(series["id"])), 1)

    def test_appears_with_the_date_it_was_due(self) -> None:
        series = self.make("cada lunes sacar la basura", title="Sacar la basura")
        copy = self.recurring.appear(self.store.get_series(series["id"]), date(2026, 11, 9), False)
        self.assertEqual((copy.due_at, copy.all_day), (self.ts(9), 1))
        stored = self.store.get_series(series["id"])
        self.assertEqual((stored["last_copy_id"], stored["last_copy_on"], stored["next_on"]), (copy.id, "2026-11-09", None))

    def test_a_past_reminder_hour_does_not_ring_when_the_user_causes_it(self) -> None:
        self.at(18)
        self.make("cada día a las 9 regar", time="09:00")
        self.assertEqual(self.store.due_unnotified(int(self.moment.timestamp())), [])

    def test_a_later_reminder_hour_rings(self) -> None:
        self.at(18)
        self.make("cada día a las 20 regar", time="20:00")
        self.assertEqual(self.store.due_unnotified(int(self.moment.timestamp())), [])
        self.at(20, 1)
        self.assertEqual(len(self.store.due_unnotified(int(self.moment.timestamp()))), 1)

    def test_a_past_hour_rings_when_it_appears_by_itself(self) -> None:
        self.at(18)
        series = self.make("cada día a las 9 regar", time="09:00")
        self.store.set_status(self.active(series["id"])[0].id, "done", 0)
        self.at(9, 1, day=11)
        copy = self.recurring.appear(self.store.get_series(series["id"]), date(2026, 11, 11), False)
        self.assertEqual(self.store.due_unnotified(int(self.moment.timestamp())), [self.store.get_task(copy.id)])


class CloseTests(CoreHarness):
    def test_completing_counts_in_completion_mode(self) -> None:
        series = self.make()
        self.assistant.handle_text(f"/hecho {self.active(series['id'])[0].id}")
        stored = self.store.get_series(series["id"])
        self.assertEqual((stored["next_on"], stored["last_closed_on"]), ("2026-11-15", "2026-11-10"))

    def test_completing_counts_in_fixed_mode(self) -> None:
        self.at(10, day=9)
        series = self.make("cada lunes sacar la basura", title="Sacar la basura")
        self.assistant.handle_text(f"/hecho {self.active(series['id'])[0].id}")
        self.assertEqual(self.store.get_series(series["id"])["next_on"], "2026-11-16")

    def test_completing_late_in_fixed_mode_goes_to_the_next_date_after_today(self) -> None:
        series = self.make("cada 5 días aunque se me pase regar")
        self.at(10, day=15)
        self.assistant.handle_text(f"/hecho {self.active(series['id'])[0].id}")
        self.assertEqual(self.store.get_series(series["id"])["next_on"], "2026-11-20")

    def test_cancelling_counts_like_once(self) -> None:
        series = self.make()
        self.at(10, day=12)
        self.assistant.handle_text(f"/borrar {self.active(series['id'])[0].id}")
        stored = self.store.get_series(series["id"])
        self.assertEqual((stored["next_on"], stored["last_closed_on"]), ("2026-11-17", "2026-11-12"))

    def test_completing_the_last_step_closes_the_copy(self) -> None:
        series = self.make(subtasks=["Llenar la jarra", "Regar"])
        copy = self.active(series["id"])[0]
        for step in self.store.subtasks(copy.id, "pending"):
            self.assistant.handle_text(f"/hecho {step.id}")
        self.assertEqual(self.store.get_task(copy.id).status, "done")
        self.assertEqual(self.store.get_series(series["id"])["next_on"], "2026-11-15")

    def test_completing_with_pending_steps_closes_the_copy(self) -> None:
        series = self.make(subtasks=["Llenar la jarra", "Regar"])
        self.assistant.handle_text(f"/hecho {self.active(series['id'])[0].id}")
        self.assertEqual(self.store.get_series(series["id"])["next_on"], "2026-11-15")

    def test_cancelling_all_pending_counts(self) -> None:
        series = self.make()
        self.assistant._confirm_bulk_cancel([self.active(series["id"])[0].id], self.moment)
        self.assertEqual(self.store.get_series(series["id"])["next_on"], "2026-11-15")

    def test_a_paused_series_still_counts(self) -> None:
        series = self.make()
        self.store.update_series(series["id"], 0, paused=1)
        self.assistant.handle_text(f"/hecho {self.active(series['id'])[0].id}")
        self.assertEqual(self.store.get_series(series["id"])["next_on"], "2026-11-15")

    def test_switch_off_still_counts(self) -> None:
        series = self.make()
        self.switch(recurring_enabled=False)
        self.assistant.handle_text(f"/hecho {self.active(series['id'])[0].id}")
        self.assertEqual(self.store.get_series(series["id"])["next_on"], "2026-11-15")

    def test_a_normal_task_is_ignored(self) -> None:
        self.make()
        task = self.store.add_task("Suelta", "casa", "media", None, "x", 0)
        self.assistant.handle_text(f"/hecho {task.id}")
        self.assertIsNone(self.series()["last_closed_on"])


class ReopenTests(CoreHarness):
    def setUp(self) -> None:
        super().setUp()
        self.series_id = self.make()["id"]
        self.copy = self.active(self.series_id)[0]
        self.assistant.handle_text(f"/hecho {self.copy.id}")

    def reopen(self, task_id: int):
        self.store.reopen(task_id, 0)
        self.recurring.on_reopened(self.store.get_task(task_id))
        return self.store.get_task(task_id)

    def test_reopening_the_latest_copy_keeps_it_active_and_cancels_the_next(self) -> None:
        self.assertEqual(self.store.get_series(self.series_id)["next_on"], "2026-11-15")
        task = self.reopen(self.copy.id)
        self.assertEqual((task.status, task.series_id), ("pending", self.series_id))
        self.assertIsNone(self.store.get_series(self.series_id)["next_on"])

    def test_reopening_an_older_copy_unlinks_it(self) -> None:
        self.at(10, day=15)
        newer = self.recurring.appear(self.store.get_series(self.series_id), date(2026, 11, 15), False)
        task = self.reopen(self.copy.id)
        self.assertEqual((task.status, task.series_id), ("pending", None))
        self.assertEqual(self.store.get_series(self.series_id)["last_copy_id"], newer.id)
        self.assertEqual([t.id for t in self.active(self.series_id)], [newer.id])

    def test_reopening_a_copy_of_a_deleted_series_unlinks_it(self) -> None:
        self.store.update_task(self.copy.id, 0, series_id=999)
        self.assertIsNone(self.reopen(self.copy.id).series_id)

    def test_reopening_a_normal_task_changes_nothing(self) -> None:
        task = self.store.add_task("Suelta", "casa", "media", None, "x", 0)
        self.recurring.on_reopened(task)
        self.assertEqual(self.store.get_series(self.series_id)["next_on"], "2026-11-15")


class MarkTests(CoreHarness):
    def test_mark_on_active_copy_and_in_lists(self) -> None:
        self.make()
        copy = self.store.pending_tasks()[0]
        self.assertEqual(self.recurring.task_mark(copy), " · 🔁 cada 5 días")
        self.assertIn("🔁 cada 5 días", self.assistant.format_task(copy))
        self.assertIn("🔁 cada 5 días", self.assistant.reminder_text(copy, self.moment))

    def test_mark_in_finished_copy_is_only_the_glyph(self) -> None:
        self.make()
        copy = self.store.pending_tasks()[0]
        self.assistant.handle_text(f"/hecho {copy.id}")
        self.assertEqual(self.recurring.task_mark(self.store.get_task(copy.id)), " · 🔁")

    def test_no_mark_for_normal_switched_off_or_unlinked(self) -> None:
        self.make()
        copy = self.store.pending_tasks()[0]
        normal = self.store.add_task("Suelta", "casa", "media", None, "x", 0)
        self.assertEqual(self.recurring.task_mark(normal), "")
        self.switch(recurring_enabled=False)
        self.assertEqual(self.recurring.task_mark(copy), "")
        self.assertNotIn("🔁", self.assistant.format_task(copy))
        self.switch(recurring_enabled=True)
        self.store.delete_series(self.series()["id"])
        self.assertEqual(self.recurring.task_mark(self.store.get_task(copy.id)), "")


class SchedulerHarness(CoreHarness):
    """El scheduler con `Recurring` conectado como lo hará `__main__.py`: reloj simulado y mensajes recogidos."""

    def setUp(self) -> None:
        super().setUp()
        self.switch(repeat_quiet_start=time(22, 0), repeat_quiet_end=time(6, 0))
        self.sent: list[str] = []
        self.scheduler = Scheduler(
            self.store, self.assistant, self.config, lambda text, buttons=None: self.sent.append(text),
            now=lambda: self.moment,
        )
        self.recurring.connect(self.scheduler)

    def tick(self, hour: int, minute: int = 0, day: int = 10) -> None:
        self.at(hour, minute, day)
        self.scheduler.tick()

    def complete(self, series_id: int) -> None:
        self.assistant.handle_text(f"/hecho {self.active(series_id)[0].id}")

    def texts(self, start: str) -> list[str]:
        return [text for text in self.sent if text.startswith(start)]


class AppearTickTests(SchedulerHarness):
    def test_midnight_brings_the_copy_without_any_message(self) -> None:
        series = self.make()
        self.complete(series["id"])  # Vuelve el 15.
        self.tick(0, 5, day=15)
        copy = self.active(series["id"])[0]
        self.assertEqual((copy.due_at, copy.all_day), (self.ts(15), 1))
        self.assertEqual(self.sent, [])

    def test_no_molestes_does_not_stop_the_copy_from_appearing(self) -> None:
        series = self.make()
        self.complete(series["id"])
        self.store.kv_set(QUIET_KEY, str(self.ts(16)))
        self.tick(0, 5, day=15)
        self.assertEqual(len(self.active(series["id"])), 1)
        self.assertEqual(self.sent, [])

    def test_always_ticks_run_before_the_quiet_cut_and_extra_ticks_after(self) -> None:
        calls: list[str] = []
        self.scheduler.always_ticks.append(lambda now: calls.append("always"))
        self.scheduler.extra_ticks.append(lambda now: calls.append("extra"))
        self.store.kv_set(QUIET_KEY, str(self.ts(16)))
        self.tick(8)
        self.assertEqual(calls, ["always"])
        self.store.kv_set(QUIET_KEY, "0")
        self.tick(8)
        self.assertEqual(calls, ["always", "always", "extra"])

    def test_three_mondays_off_leave_one_copy_with_the_last_monday(self) -> None:
        self.at(10, day=9)
        series = self.make("cada lunes sacar la basura", title="Sacar la basura")
        self.complete(series["id"])  # Toca el 16, el 23 y el 30.
        self.moment = datetime(2026, 12, 1, 9, 0, tzinfo=TZ)
        self.scheduler.tick()
        copy = self.active(series["id"])[0]
        self.assertEqual(len(self.active(series["id"])), 1)
        self.assertEqual(copy.due_at, self.ts(30))
        self.assertLess(copy.overdue_from, int(self.moment.timestamp()))  # Sale en «Atrasadas».
        self.assertEqual(self.store.get_series(series["id"])["last_copy_on"], "2026-11-30")

    def test_no_second_copy_while_one_is_active(self) -> None:
        series = self.make()
        self.tick(0, 5, day=20)
        self.assertEqual(len(self.active(series["id"])), 1)
        self.assertEqual(self.active(series["id"])[0].due_at, self.ts(10))

    def test_a_paused_series_does_not_appear(self) -> None:
        series = self.make()
        self.complete(series["id"])
        self.store.update_series(series["id"], 0, paused=1)
        self.tick(0, 5, day=20)
        self.assertEqual(self.active(series["id"]), [])

    def test_switch_off_creates_nothing_and_turning_it_on_recalculates(self) -> None:
        series = self.make()
        self.tick(8)  # Ya vio el interruptor encendido.
        self.complete(series["id"])  # next_on = 15
        self.switch(recurring_enabled=False)
        self.tick(0, 5, day=20)
        self.assertEqual(self.active(series["id"]), [])
        self.assertEqual(self.store.get_series(series["id"])["next_on"], "2026-11-15")
        self.switch(recurring_enabled=True)
        self.tick(0, 10, day=20)  # RF-45: en modo «desde que se completa» no aparece antes de hoy.
        copy = self.active(series["id"])[0]
        self.assertEqual(copy.due_at, self.ts(20))

    def test_turning_it_on_in_fixed_mode_does_not_bring_old_dates(self) -> None:
        self.at(10, day=9)
        series = self.make("cada lunes sacar la basura", title="Sacar la basura")
        self.tick(10, 1, day=9)
        self.complete(series["id"])
        self.switch(recurring_enabled=False)
        self.tick(0, 5, day=24)
        self.switch(recurring_enabled=True)
        self.tick(0, 10, day=24)  # Martes: la próxima es el lunes 30; no aparece la del 16 ni la del 23.
        self.assertEqual(self.active(series["id"]), [])
        self.assertEqual(self.store.get_series(series["id"])["next_on"], "2026-11-30")


class ReminderTickTests(SchedulerHarness):
    def test_a_copy_without_hour_sends_no_alarm(self) -> None:
        self.make()
        self.tick(12)
        self.assertEqual(self.texts("⏰"), [])

    def test_a_copy_with_hour_sends_its_alarm_with_mark(self) -> None:
        self.make("cada 5 días a las 18 regar", time="18:00")
        self.tick(18, 1)
        alarms = self.texts("⏰")
        self.assertEqual(len(alarms), 1)
        self.assertIn("🔁 cada 5 días", alarms[0])

    def test_summary_on_lists_todays_copy_with_mark(self) -> None:
        self.make()
        self.tick(8)
        summary = self.sent[0]
        self.assertIn("Regar las plantas", summary)
        self.assertIn("🔁 cada 5 días", summary)

    def test_summary_on_lists_a_past_copy_with_mark(self) -> None:
        self.make()
        self.tick(8, day=12)
        self.assertIn("🔁 cada 5 días", self.sent[0])
        self.assertIn("Atrasad", self.sent[0])


class MorningMessageTests(SchedulerHarness):
    def setUp(self) -> None:
        super().setUp()
        self.switch(summary_enabled=False)

    def test_one_message_at_the_default_hour(self) -> None:
        self.at(7, 0)
        self.make()
        self.tick(7, 29)
        self.assertEqual(self.sent, [])
        self.tick(7, 30)
        self.assertEqual(self.sent, ["🔁 Hoy te tocan:\n• Regar las plantas · 🔁 cada 5 días"])
        self.tick(9)
        self.assertEqual(len(self.sent), 1)

    def test_it_uses_the_last_hour_the_summary_had(self) -> None:
        self.store.kv_set(SUMMARY_TIME_KEY, "09:00")
        self.at(7, 0)
        self.make()
        self.tick(8, 59)
        self.assertEqual(self.sent, [])
        self.tick(9)
        self.assertEqual(len(self.texts("🔁 Hoy te tocan:")), 1)

    def test_late_start_sends_it_on_the_first_check(self) -> None:
        self.at(7, 0)
        self.make()
        self.tick(15)
        self.assertEqual(len(self.texts("🔁 Hoy te tocan:")), 1)

    def test_nothing_without_copies(self) -> None:
        self.tick(8)
        self.assertEqual(self.sent, [])

    def test_nothing_with_the_switch_off(self) -> None:
        self.at(7, 0)
        self.make()
        self.switch(recurring_enabled=False)
        self.tick(8)
        self.assertEqual(self.sent, [])

    def test_nothing_when_the_summary_is_on(self) -> None:
        self.switch(summary_enabled=True)
        self.make()
        self.tick(8)
        self.assertEqual(self.texts("🔁 Hoy te tocan:"), [])

    def test_copies_with_hour_and_a_user_creation_after_the_hour_stay_out(self) -> None:
        self.tick(7, 30)  # Ya pasó el mensaje de hoy.
        self.make("cada 5 días a las 18 regar", time="18:00")
        self.tick(8)
        self.assertEqual(self.sent, [])

    def test_no_molestes_holds_it_until_it_ends(self) -> None:
        self.at(7, 0)
        self.make()
        self.store.kv_set(QUIET_KEY, str(self.ts(10, 9)))
        self.tick(8)
        self.assertEqual(self.sent, [])
        self.tick(9, 1)
        self.assertEqual(len(self.texts("🔁 Hoy te tocan:")), 1)


class InsistTickTests(SchedulerHarness):
    def appear_at_midnight(self) -> int:
        series = self.make(repeat_minutes=60)
        self.complete(series["id"])
        self.tick(0, 5, day=15)
        return series["id"]

    def test_a_copy_without_hour_starts_at_the_summary_hour(self) -> None:
        self.appear_at_midnight()
        self.tick(7, 29, day=15)
        self.assertEqual(self.texts("🔔"), [])
        self.tick(7, 30, day=15)
        insists = self.texts("🔔")
        self.assertEqual(len(insists), 1)
        self.assertIn("🔁 cada 5 días", insists[0])
        self.tick(7, 40, day=15)
        self.assertEqual(len(self.texts("🔔")), 1)
        self.tick(8, 31, day=15)  # Después sigue _send_repeats, cada N minutos.
        self.assertEqual(len(self.texts("🔔")), 2)

    def test_it_uses_the_summary_hour_when_the_summary_is_off(self) -> None:
        self.switch(summary_enabled=False)
        self.store.kv_set(SUMMARY_TIME_KEY, "09:00")
        self.appear_at_midnight()
        self.tick(8, 59, day=15)
        self.assertEqual(self.texts("🔔"), [])
        self.tick(9, day=15)
        self.assertEqual(len(self.texts("🔔")), 1)

    def test_a_copy_that_appears_late_starts_when_it_appears(self) -> None:
        series = self.make(repeat_minutes=60)
        self.complete(series["id"])
        self.tick(9, day=15)  # Hermes arrancó tarde: aparece y empieza en la misma revisión.
        self.assertEqual(len(self.texts("🔔")), 1)

    def test_it_respects_the_quiet_hours(self) -> None:
        self.switch(repeat_quiet_start=time(20, 0), repeat_quiet_end=time(10, 30))
        self.appear_at_midnight()
        self.tick(9, day=15)
        self.assertEqual(self.texts("🔔"), [])
        self.tick(10, 31, day=15)
        self.assertEqual(len(self.texts("🔔")), 1)

    def test_no_molestes_holds_it(self) -> None:
        self.appear_at_midnight()
        self.store.kv_set(QUIET_KEY, str(self.ts(15, 9)))
        self.tick(8, day=15)
        self.assertEqual(self.texts("🔔"), [])

    def test_a_copy_without_insistir_is_left_alone(self) -> None:
        series = self.make("cada 5 días regar")
        self.complete(series["id"])
        self.tick(8, day=15)
        self.assertEqual(self.texts("🔔"), [])

    def test_switch_off_still_insists_and_sends_no_rf55_message(self) -> None:
        """RF-32 y RF-50: apagado el interruptor, la copia sin hora sigue insistiendo; RF-55 se calla."""
        self.switch(summary_enabled=False)
        self.appear_at_midnight()
        self.switch(recurring_enabled=False)
        self.tick(7, 29, day=15)
        self.assertEqual(self.texts("🔔"), [])
        self.tick(8, day=15)
        self.assertEqual(len(self.texts("🔔")), 1)
        self.assertEqual(self.texts("🔁 Hoy te tocan"), [])


# --- T13: cancelar y editar la copia activa, preguntas sin botones -------------------------------


class LifecycleHarness(CoreHarness):
    """Como `CoreHarness`, con los ganchos de cancelar, editar y responder conectados."""

    def setUp(self) -> None:
        super().setUp()
        self.assistant.cancel_guards.append(self.recurring.cancel_guard)
        self.assistant.edit_hooks.append(self.recurring.edit_hook)
        self.assistant.answer_hooks.append(self.recurring.answer_hook)
        self.assistant.button_hooks.update(self.recurring.button_hooks())

    def copy(self, series_id: int | None = None):
        return self.active(series_id or self.series()["id"])[0]

    def cancel(self, channel: str = "telegram") -> Reply:
        return self.say("cancela regar", channel=channel, name="cancel_task", task_id=self.copy().id)

    def button(self, data: str) -> Reply:
        return self.assistant.handle_button(data)

    def question(self) -> str | None:
        return self.store.kv_get("recurring_question") or None


class CancelGuardTests(LifecycleHarness):
    def test_telegram_asks_with_buttons_and_cancels_nothing(self) -> None:
        self.make()
        copy = self.copy()
        reply = self.cancel()
        self.assertEqual(
            reply.text, "«Regar las plantas» es recurrente (🔁 cada 5 días). ¿La cancelo solo esta vez o para siempre?"
        )
        self.assertEqual(
            reply.buttons, [[("Solo esta vez", f"rcancel1:{copy.id}"), ("Para siempre", f"rcancelall:{copy.id}")]]
        )
        self.assertFalse(reply.awaits_answer)
        self.assertEqual(self.store.get_task(copy.id).status, "pending")
        self.assertIsNone(self.question())

    def test_page_and_home_ask_in_text_and_keep_the_question(self) -> None:
        self.make()
        for channel in ("page", "home"):
            reply = self.cancel(channel)
            self.assertEqual((reply.text, reply.buttons, reply.awaits_answer), ("¿Solo esta vez o para siempre?", [], True))
            question = json.loads(self.store.kv_get("recurring_question"))
            self.assertEqual((question["channel"], question["kind"]), (channel, "cancel"))
            self.assertEqual(question["expires"], int(self.moment.timestamp()) + 120)
            self.assertEqual(self.copy().status, "pending")

    def test_a_normal_task_a_step_and_switch_off_cancel_without_asking(self) -> None:
        normal = self.store.add_task("Suelta", "casa", "media", None, "x", 0)
        self.say("cancela", name="cancel_task", task_id=normal.id)
        self.assertEqual(self.store.get_task(normal.id).status, "cancelled")
        series = self.make(subtasks=["Llenar la jarra", "Regar"])
        step = self.store.subtasks(self.copy(series["id"]).id, "pending")[0]
        self.say("cancela paso", name="cancel_task", task_id=step.id)
        self.assertEqual(self.store.get_task(step.id).status, "cancelled")
        self.switch(recurring_enabled=False)
        reply = self.cancel()
        self.assertTrue(reply.text.startswith("🗑 Cancelada"))
        self.assertEqual(self.store.get_series(series["id"])["next_on"], "2026-11-15")  # cuenta como «Solo esta vez»

    def test_a_paused_series_cancels_without_asking(self) -> None:
        series = self.make()
        self.store.update_series(series["id"], 0, paused=1)
        self.assertTrue(self.cancel().text.startswith("🗑 Cancelada"))

    def test_cancelling_all_pending_does_not_ask_and_the_series_goes_on(self) -> None:
        series = self.make()
        self.say("cancela todas mis tareas pendientes", name="chat")
        reply = self.say("sí", name="chat")
        self.assertTrue(reply.text.startswith("🗑"))
        self.assertEqual(self.store.get_series(series["id"])["next_on"], "2026-11-15")


class CancelOnceForeverTests(LifecycleHarness):
    def test_once_button_cancels_with_steps_and_the_series_goes_on_in_completion_mode(self) -> None:
        series = self.make(subtasks=["Llenar la jarra", "Regar"])
        copy = self.copy()
        reply = self.button(f"rcancel1:{copy.id}")
        self.assertEqual(reply.text.splitlines()[0], "🗑 Cancelada solo esta vez: Regar las plantas. Vuelve en 5 días.")
        self.assertEqual(self.store.get_task(copy.id).status, "cancelled")
        self.assertTrue(all(s.status == "cancelled" for s in self.store.subtasks(copy.id)))
        self.assertEqual(self.store.get_series(series["id"])["next_on"], "2026-11-15")

    def test_once_in_fixed_mode_says_the_next_date(self) -> None:
        self.at(10, day=9)
        series = self.make("cada lunes sacar la basura", title="Sacar la basura")
        reply = self.button(f"rcancel1:{self.copy(series['id']).id}")
        self.assertEqual(reply.text, "🗑 Cancelada solo esta vez: Sacar la basura. Vuelve el lun 16 nov.")
        self.assertIsNotNone(self.store.get_series(series["id"]))

    def test_forever_cancels_the_copy_and_deletes_the_series(self) -> None:
        series = self.make()
        copy = self.copy()
        reply = self.button(f"rcancelall:{copy.id}")
        self.assertEqual(reply.text, "🗑 Cancelada: Regar las plantas. La serie terminó: no vuelve más.")
        self.assertEqual(self.store.get_task(copy.id).status, "cancelled")
        self.assertIsNone(self.store.get_task(copy.id).series_id)
        self.assertIsNone(self.store.get_series(series["id"]))

    def test_late_buttons_do_nothing(self) -> None:
        series = self.make()
        copy = self.copy()
        self.store.update_series(series["id"], 0, paused=1)
        for data in (f"rcancel1:{copy.id}", f"rcancelall:{copy.id}"):
            self.assertEqual(self.button(data).text, "Esa tarea ya cambió")
        self.store.update_series(series["id"], 0, paused=0)
        self.store.set_status(copy.id, "done", 0)
        self.assertEqual(self.button(f"rcancel1:{copy.id}").text, "Esa tarea ya cambió")
        self.assertEqual(self.button("rcancel1:999").text, "Esa tarea ya cambió")
        self.assertEqual(self.store.get_task(copy.id).status, "done")
        self.assertIsNotNone(self.store.get_series(series["id"]))

    def test_an_unlinked_copy_is_not_active(self) -> None:
        series = self.make()
        copy = self.copy()
        self.store.update_task(copy.id, 0, series_id=None)
        self.assertEqual(self.button(f"rcancel1:{copy.id}").text, "Esa tarea ya cambió")
        self.assertEqual(self.store.get_task(copy.id).status, "pending")
        self.assertIsNotNone(self.store.get_series(series["id"]))

    def test_deleted_series_is_late(self) -> None:
        series = self.make()
        copy = self.copy()
        self.store.delete_series(series["id"])
        self.assertEqual(self.button(f"rcancelall:{copy.id}").text, "Esa tarea ya cambió")
        self.assertEqual(self.store.get_task(copy.id).status, "pending")


class AnswerTests(LifecycleHarness):
    def test_text_answers_cancel_once_and_forever(self) -> None:
        series = self.make()
        self.cancel("page")
        reply = self.assistant.handle_text("solo esta vez", channel="page")
        self.assertTrue(reply.text.startswith("🗑 Cancelada solo esta vez"))
        self.assertIsNone(self.question())
        self.assertIsNotNone(self.store.get_series(series["id"]))
        self.at(10, day=15)
        self.recurring.appear(self.store.get_series(series["id"]), date(2026, 11, 15), False)
        self.cancel("home")
        reply = self.assistant.handle_text("para siempre", spoken=True, channel="home")
        self.assertIn("La serie terminó", reply.text)
        self.assertIsNone(self.store.get_series(series["id"]))

    def test_an_answer_at_exactly_two_minutes_still_counts(self) -> None:
        series = self.make()
        self.cancel("page")
        self.moment += timedelta(seconds=120)
        self.assertTrue(self.assistant.handle_text("para siempre", channel="page").text.startswith("🗑"))
        self.assertIsNone(self.store.get_series(series["id"]))

    def test_expired_answer_cancels_nothing_says_so_and_is_handled_as_a_normal_order(self) -> None:
        series = self.make()
        self.cancel("page")
        self.moment += timedelta(seconds=121)
        self.llm.next = intent("chat")
        reply = self.assistant.handle_text("para siempre", channel="page")
        self.assertTrue(reply.text.startswith("No cancelé nada.\n\n"))
        self.assertEqual(self.copy(series["id"]).status, "pending")
        self.assertIsNone(self.question())

    def test_answer_from_another_channel_is_ignored_and_keeps_the_question(self) -> None:
        series = self.make()
        self.cancel("page")
        self.llm.next = intent("chat")
        reply = self.assistant.handle_text("para siempre", channel="home")
        self.assertNotIn("No cancelé nada", reply.text)
        self.assertEqual(self.copy(series["id"]).status, "pending")
        self.assertTrue(self.assistant.handle_text("solo esta vez", channel="page").text.startswith("🗑"))

    def test_a_phrase_that_is_not_an_answer_says_nothing_cancelled_and_runs_as_an_order(self) -> None:
        series = self.make()
        self.cancel("page")
        reply = self.say("anota comprar leche", channel="page", title="Comprar leche")
        self.assertTrue(reply.text.startswith("No cancelé nada.\n\n"))
        self.assertIn("Listo, la anoté", reply.text)
        self.assertEqual(self.copy(series["id"]).status, "pending")
        self.assertEqual(len(self.store.pending_tasks()), 2)

    def test_an_answer_with_both_options_cancels_nothing(self) -> None:
        series = self.make()
        self.cancel("page")
        self.llm.next = intent("chat")
        reply = self.assistant.handle_text("solo esta vez o para siempre", channel="page")
        self.assertTrue(reply.text.startswith("No cancelé nada."))
        self.assertEqual(self.copy(series["id"]).status, "pending")

    def test_answer_after_the_copy_changed_says_so(self) -> None:
        series = self.make()
        copy = self.copy()
        self.cancel("page")
        self.store.set_status(copy.id, "done", 0)
        self.assertEqual(self.assistant.handle_text("para siempre", channel="page").text, "Esa tarea ya cambió")
        self.assertIsNotNone(self.store.get_series(series["id"]))

    def test_no_question_means_normal_handling(self) -> None:
        self.assertIsNone(self.recurring.answer_hook("para siempre", self.moment))

    def test_days_answer_creates_the_series(self) -> None:
        reply = self.say("dos veces por semana hacer yoga", channel="page", title="Hacer yoga")
        self.assertTrue(reply.awaits_answer)
        reply = self.assistant.handle_text("martes y viernes", channel="page")
        found = self.series()
        self.assertEqual((found["weekdays"], found["every"], found["title"]), ("1,4", 1, "Hacer yoga"))
        self.assertIn("Listo, nueva recurrente", reply.text)
        self.assertIsNone(self.question())

    def test_days_answer_that_is_not_days_creates_nothing(self) -> None:
        self.say("dos veces por semana hacer yoga", channel="page", title="Hacer yoga")
        self.llm.next = intent("chat")
        reply = self.assistant.handle_text("qué hora es", channel="page")
        self.assertTrue(reply.text.startswith("No creé la recurrente.\n\n"))
        self.assertEqual(self.store.series_list(), [])

    def test_days_answer_expired(self) -> None:
        self.say("dos veces por semana hacer yoga", channel="page", title="Hacer yoga")
        self.moment += timedelta(seconds=200)
        self.llm.next = intent("chat")
        reply = self.assistant.handle_text("martes y viernes", channel="page")
        self.assertTrue(reply.text.startswith("No creé la recurrente.\n\n"))
        self.assertEqual(self.store.series_list(), [])

    def test_expire_question_only_answers_a_pending_question_of_that_channel(self) -> None:
        self.make()
        self.assertIsNone(self.recurring.expire_question("home"))
        self.cancel("home")
        self.assertIsNone(self.recurring.expire_question("page"))
        self.assertEqual(self.recurring.expire_question("home"), "No cancelé nada.")
        self.assertIsNone(self.recurring.expire_question("home"))
        self.assertEqual(self.copy().status, "pending")

    def test_expire_question_texts(self) -> None:
        self.say("dos veces por semana hacer yoga", channel="page", title="Hacer yoga")
        self.assertEqual(self.recurring.expire_question("page"), "No creé la recurrente.")
        self.make()
        self.say("mejor ponla en casa", channel="home", name="edit_task", task_id=self.copy().id, category="casa")
        self.assertEqual(self.recurring.expire_question("home"), "El cambio quedó solo en esta tarea.")


class EditTests(LifecycleHarness):
    def edit(self, channel: str = "telegram", **fields) -> Reply:
        return self.say("mejor así", channel=channel, name="edit_task", task_id=self.copy().id, **fields)

    def test_telegram_applies_to_the_copy_and_asks_with_buttons(self) -> None:
        series = self.make()
        copy = self.copy()
        reply = self.edit(category="casa")
        self.assertEqual(self.store.get_task(copy.id).category, "casa")
        self.assertTrue(reply.text.startswith("Corregida:"))
        self.assertTrue(reply.text.endswith("\n\n¿Solo esta vez o también las próximas?"))
        self.assertNotIn("Cambié esta tarea", reply.text)
        self.assertEqual(
            reply.buttons, [[("Solo esta vez", f"redit1:{copy.id}"), ("También las próximas", f"reditall:{copy.id}")]]
        )
        self.assertEqual(self.store.get_series(series["id"])["category"], "personal")

    def test_forward_button_copies_to_the_template_only_what_changed(self) -> None:
        series = self.make(subtasks=["Llenar la jarra"])
        copy = self.copy()
        self.edit(category="casa", urgency="alta", title="Regar el jardín")
        reply = self.button(f"reditall:{copy.id}")
        self.assertEqual(reply.text, "Listo: las próximas también saldrán así.")
        stored = self.store.get_series(series["id"])
        self.assertEqual((stored["category"], stored["urgency"], stored["title"]), ("casa", "alta", "Regar el jardín"))
        self.assertEqual((stored["steps"], stored["next_on"], stored["anchor"]), (["Llenar la jarra"], None, "2026-11-10"))
        self.assertIsNone(self.store.kv_get(f"recurring_edit:{copy.id}") or None)

    def test_once_button_keeps_the_template(self) -> None:
        series = self.make()
        copy = self.copy()
        self.edit(urgency="alta")
        self.assertEqual(self.button(f"redit1:{copy.id}").text, "El cambio quedó solo en esta tarea.")
        self.assertEqual(self.store.get_series(series["id"])["urgency"], "media")
        self.assertEqual(self.button(f"reditall:{copy.id}").text, "Esa tarea ya cambió")

    def test_insist_change_goes_to_the_template(self) -> None:
        series = self.make()
        copy = self.copy()
        self.edit(repeat_minutes=45)
        self.button(f"reditall:{copy.id}")
        self.assertEqual(self.store.get_series(series["id"])["repeat_minutes"], 45)

    def test_late_forward_button_does_nothing(self) -> None:
        series = self.make()
        copy = self.copy()
        self.edit(urgency="alta")
        self.store.update_series(series["id"], 0, paused=1)
        self.assertEqual(self.button(f"reditall:{copy.id}").text, "Esa tarea ya cambió")
        self.assertEqual(self.store.get_series(series["id"])["urgency"], "media")

    def test_page_and_home_ask_in_text_and_the_answer_forwards(self) -> None:
        series = self.make()
        for channel, urgency in (("page", "alta"), ("home", "baja")):
            reply = self.edit(channel, urgency=urgency)
            self.assertTrue(reply.text.endswith("¿Solo esta vez o también las próximas?"))
            self.assertTrue(reply.awaits_answer)
            answer = self.assistant.handle_text("también las próximas", channel=channel)
            self.assertEqual(answer.text, "Listo: las próximas también saldrán así.")
            self.assertEqual(self.store.get_series(series["id"])["urgency"], urgency)

    def test_once_answer_and_no_answer_keep_it_in_the_copy(self) -> None:
        series = self.make()
        self.edit("page", urgency="alta")
        reply = self.assistant.handle_text("solo esta vez", channel="page")
        self.assertEqual(reply.text, "El cambio quedó solo en esta tarea.")
        self.edit("page", urgency="baja")
        self.moment += timedelta(seconds=130)
        self.llm.next = intent("chat")
        reply = self.assistant.handle_text("también las próximas", channel="page")
        self.assertTrue(reply.text.startswith("El cambio quedó solo en esta tarea.\n\n"))
        self.assertEqual(self.store.get_series(series["id"])["urgency"], "media")
        self.assertEqual(self.copy().urgency, "baja")

    def test_dates_steps_normal_tasks_and_switch_off_do_not_ask(self) -> None:
        series = self.make(subtasks=["Llenar la jarra"])
        step = self.store.subtasks(self.copy().id, "pending")[0]
        self.say("renombra", name="edit_task", task_id=step.id, title="Llenar el balde")
        self.assertEqual(self.store.get_task(step.id).title, "Llenar el balde")
        reply = self.edit(date="2026-11-12", time="09:00")
        self.assertNotIn("¿Solo esta vez", reply.text)
        normal = self.store.add_task("Suelta", "casa", "media", None, "x", 0)
        reply = self.say("cambia", name="edit_task", task_id=normal.id, urgency="alta")
        self.assertNotIn("¿Solo esta vez", reply.text)
        self.switch(recurring_enabled=False)
        reply = self.edit(urgency="baja")
        self.assertNotIn("¿Solo esta vez", reply.text)
        self.assertIsNone(self.question())
        self.assertEqual(self.store.get_series(series["id"])["urgency"], "media")

    def test_forward_changes_ignores_dates_and_steps(self) -> None:
        series = self.make(subtasks=["Llenar la jarra"])
        copy = self.copy()
        reply = self.recurring.forward_changes(copy.id, {"urgency": "alta", "due_at": 5, "steps": ["x"], "series_id": None})
        self.assertEqual(reply.text, "Listo: las próximas también saldrán así.")
        stored = self.store.get_series(series["id"])
        self.assertEqual((stored["urgency"], stored["steps"]), ("alta", ["Llenar la jarra"]))
        self.assertEqual(self.store.get_task(copy.id).series_id, series["id"])


# --- T14: datos y acciones de la página ----------------------------------------------------------

FORM = {
    "title": "Revisar el filtro", "category": "casa", "urgency": "alta", "steps": ["Abrir", "Limpiar"],
    "kind": "days", "every": 3, "mode": "completion", "remind_at": "", "deadline_days": "", "repeat_minutes": "",
}


class PageHarness(LifecycleHarness):
    def act(self, action: str, **payload):
        return self.recurring.apply({"action": action, **payload})

    def create(self, **over):
        return self.act("series_create", **{**FORM, **over})

    def done(self, task_id: int, day: int) -> None:
        self.at(10, 0, day)
        self.say("listo", name="complete_task", task_id=task_id)


class SnapshotTests(PageHarness):
    def test_empty_and_switch(self) -> None:
        self.assertEqual(self.recurring.snapshot(), {"recurring": {"enabled": True, "series": []}})
        self.switch(recurring_enabled=False)
        self.assertFalse(self.recurring.snapshot()["recurring"]["enabled"])

    def test_series_fields_and_texts(self) -> None:
        self.make(subtasks=["Llenar la jarra"], time="08:00")
        series = self.series()
        row = self.recurring.snapshot()["recurring"]["series"][0]
        self.assertEqual(
            set(row),
            {"id", "title", "category", "urgency", "steps", "kind", "every", "weekdays", "month_day", "mode",
             "remind_at", "deadline_days", "repeat_minutes", "paused", "interval_text", "mode_text", "state_text",
             "next_sort"},
        )
        self.assertEqual((row["id"], row["title"], row["kind"], row["every"]), (series["id"], "Regar las plantas", "days", 5))
        self.assertEqual((row["steps"], row["weekdays"], row["paused"], row["remind_at"]), (["Llenar la jarra"], [], False, "08:00"))
        self.assertEqual((row["interval_text"], row["mode_text"]), ("cada 5 días", "desde que se completa"))
        self.assertEqual(row["state_text"], "Activa desde mar 10 nov · vuelve 5 días después de completarla")
        self.assertEqual(row["next_sort"], "2026-11-15")

    def test_state_texts_without_copy_and_paused(self) -> None:
        self.make("cada lunes sacar la basura", title="Sacar la basura")
        series = self.series()
        row = self.recurring.snapshot()["recurring"]["series"][0]
        self.assertEqual(row["state_text"], "Vuelve el lun 16 nov")
        self.assertEqual((row["weekdays"], row["next_sort"]), ([0], "2026-11-16"))
        self.act("series_pause", id=series["id"])
        row = self.recurring.snapshot()["recurring"]["series"][0]
        self.assertEqual((row["state_text"], row["paused"]), ("En pausa", True))

    def test_order_running_by_next_appearance_then_paused_by_title(self) -> None:
        base = dict(
            category="casa", urgency="media", steps=[], kind="weeks", every=1, weekdays=None, month_day=None,
            mode="completion", anchor="2026-11-01", paused=0,
        )
        for title, next_on, paused in (
            ("Zeta", "2026-11-20", 0), ("Beta", "2026-11-12", 0), ("Pausa B", "2026-11-11", 1),
            ("Alfa", "2026-11-12", 0), ("Pausa A", "2026-11-30", 1),
        ):
            self.store.add_series(NOW, title=title, next_on=next_on, **{**base, "paused": paused})
        titles = [row["title"] for row in self.recurring.snapshot()["recurring"]["series"]]
        self.assertEqual(titles, ["Alfa", "Beta", "Zeta", "Pausa A", "Pausa B"])


class CreateFromFormTests(PageHarness):
    def test_creates_series_and_first_copy_today(self) -> None:
        reply = self.create(remind_at="11:00", deadline_days="2", repeat_minutes="30")
        self.assertTrue(reply["ok"])
        self.assertIn("Revisar el filtro", reply["message"])
        series = self.series()
        self.assertEqual(
            (series["title"], series["category"], series["urgency"], series["steps"], series["kind"], series["every"]),
            ("Revisar el filtro", "casa", "alta", ["Abrir", "Limpiar"], "days", 3),
        )
        self.assertEqual((series["mode"], series["remind_at"], series["deadline_days"], series["repeat_minutes"]),
                         ("completion", "11:00", 2, 30))
        self.assertEqual((series["anchor"], series["paused"]), ("2026-11-10", 0))
        copy = self.copy()
        self.assertEqual((copy.title, copy.category, copy.urgency), ("Revisar el filtro", "casa", "alta"))
        self.assertEqual(copy.due_at, self.ts(10, 11))
        self.assertFalse(copy.all_day)
        self.assertIsNone(copy.notified_at)
        self.assertEqual([t.title for t in self.store.subtasks(copy.id, "pending")], ["Abrir", "Limpiar"])

    def test_defaults_blank_category_personal_and_normal_urgency(self) -> None:
        self.create(category="", urgency="")
        series = self.series()
        self.assertEqual((series["category"], series["urgency"]), ("personal", "media"))

    def test_reminder_already_gone_is_not_notified_later(self) -> None:
        self.create(remind_at="09:00")
        self.assertEqual(self.copy().notified_at, int(self.moment.timestamp()))

    def test_weekly_days_wait_for_their_day(self) -> None:
        reply = self.create(kind="weekdays", weekdays=[3], every=1, mode="")
        series = self.series()
        self.assertEqual((series["weekdays"], series["next_on"], series["mode"]), ("3", "2026-11-12", "fixed"))
        self.assertEqual(self.active(series["id"]), [])
        self.assertIn("jue 12 nov", reply["message"])

    def test_invalid_form_saves_nothing_and_points_to_the_field(self) -> None:
        for over, field in (
            ({"title": " "}, "title"), ({"kind": ""}, "kind"), ({"every": 400}, "every"),
            ({"kind": "weekdays", "weekdays": []}, "weekdays"), ({"deadline_days": 31}, "deadline_days"),
            ({"category": "marte"}, "category"),
        ):
            with self.assertRaises(FormError) as caught:
                self.create(**over)
            self.assertEqual(caught.exception.field, field)
            self.assertEqual(self.store.series_list(), [])
            self.assertEqual(self.store.pending_tasks(), [])

    def test_switch_off_creates_nothing(self) -> None:
        self.switch(recurring_enabled=False)
        with self.assertRaises(ValueError):
            self.create()
        self.assertEqual(self.store.series_list(), [])

    def test_unknown_action_and_bad_payload(self) -> None:
        with self.assertRaises(ValueError):
            self.act("otra")
        with self.assertRaises(ValueError):
            self.recurring.apply("x")


class UpdateTests(PageHarness):
    def test_template_only_does_not_touch_copy_or_dates(self) -> None:
        self.create()
        series = self.series()
        copy = self.copy()
        before = (series["anchor"], series["next_on"], series["last_copy_id"])
        self.act("series_update", id=series["id"], **{**FORM, "title": "Otro", "urgency": "baja", "steps": ["Uno"],
                                                       "remind_at": "07:00", "repeat_minutes": 20})
        stored = self.series()
        self.assertEqual((stored["title"], stored["urgency"], stored["steps"], stored["remind_at"], stored["repeat_minutes"]),
                         ("Otro", "baja", ["Uno"], "07:00", 20))
        self.assertEqual((stored["anchor"], stored["next_on"], stored["last_copy_id"]), before)
        same = self.store.get_task(copy.id)
        self.assertEqual((same.title, same.urgency, same.due_at, same.status), (copy.title, copy.urgency, copy.due_at, "pending"))
        self.assertEqual(len(self.store.pending_tasks()), 3)

    def test_unknown_series_and_invalid_form(self) -> None:
        with self.assertRaises(ValueError):
            self.act("series_update", id=99, **FORM)
        self.create()
        with self.assertRaises(FormError):
            self.act("series_update", id=self.series()["id"], **{**FORM, "every": 0})
        self.assertEqual(self.series()["every"], 3)

    def test_interval_change_with_active_copy_waits_for_closing(self) -> None:
        self.create()
        series = self.series()
        self.act("series_update", id=series["id"], **{**FORM, "every": 2})
        stored = self.series()
        self.assertEqual((stored["every"], stored["next_on"]), (2, None))
        self.assertEqual(len(self.active(series["id"])), 1)

    def test_interval_change_in_the_future_leaves_no_copy_yet(self) -> None:
        self.create()
        series = self.series()
        self.done(self.copy().id, 12)
        self.assertEqual(self.series()["next_on"], "2026-11-15")
        self.at(10, 0, 13)
        self.act("series_update", id=series["id"], **{**FORM, "every": 7})
        stored = self.series()
        self.assertEqual(stored["next_on"], "2026-11-19")  # completada el 12, más 7 días
        self.assertEqual(self.active(series["id"]), [])

    def test_past_recalculated_date_makes_the_copy_appear_today(self) -> None:
        self.create()
        series = self.series()
        self.done(self.copy().id, 12)
        self.at(10, 0, 20)
        reply = self.act("series_update", id=series["id"], **{**FORM, "every": 2})
        stored = self.series()
        copy = self.copy()
        self.assertEqual(copy.due_at, self.ts(20))
        self.assertTrue(copy.all_day)
        self.assertEqual((stored["next_on"], stored["last_copy_on"], stored["last_copy_id"]), (None, "2026-11-20", copy.id))
        self.assertIn("hoy", reply["message"])

    def test_switch_to_a_mode_change_recalculates_too(self) -> None:
        self.create(kind="weeks", every=1, mode="completion")
        series = self.series()
        self.done(self.copy().id, 12)
        self.at(10, 0, 13)
        self.act("series_update", id=series["id"], **{**FORM, "kind": "weeks", "every": 1, "mode": "fixed"})
        stored = self.series()
        self.assertEqual((stored["mode"], stored["next_on"]), ("fixed", "2026-11-17"))  # fecha fija desde el 10

    def test_reminder_that_already_passed_does_not_ring_later(self) -> None:
        self.create(remind_at="08:00")
        series = self.series()
        self.done(self.copy().id, 12)
        self.at(10, 0, 20)
        self.act("series_update", id=series["id"], **{**FORM, "every": 2, "remind_at": "08:00"})
        copy = self.copy()
        self.assertEqual((copy.due_at, copy.notified_at), (self.ts(20, 8), int(self.moment.timestamp())))

    def test_reminder_still_ahead_keeps_its_alert(self) -> None:
        self.create()
        series = self.series()
        self.done(self.copy().id, 12)
        self.at(10, 0, 20)
        self.act("series_update", id=series["id"], **{**FORM, "every": 2, "remind_at": "22:00"})
        copy = self.copy()
        self.assertEqual((copy.due_at, copy.notified_at), (self.ts(20, 22), None))

    def test_series_without_copies_recalculates_from_today(self) -> None:
        self.create(kind="weekdays", weekdays=[3], every=1, mode="")
        series = self.series()
        self.assertIsNone(series["last_copy_on"])
        self.act("series_update", id=series["id"], **{**FORM, "kind": "days", "every": 2})
        stored = self.series()
        self.assertEqual((stored["anchor"], stored["next_on"], stored["weekdays"]), ("2026-11-10", None, None))
        self.assertEqual(len(self.active(series["id"])), 1)

    def test_paused_series_recalculates_without_a_copy(self) -> None:
        self.create()
        series = self.series()
        self.done(self.copy().id, 12)
        self.act("series_pause", id=series["id"])
        self.at(10, 0, 20)
        self.act("series_update", id=series["id"], **{**FORM, "every": 2})
        self.assertEqual(self.active(series["id"]), [])
        self.assertEqual(self.series()["next_on"], "2026-11-20")

    def test_switch_off_saves_but_makes_no_copy(self) -> None:
        self.create()
        series = self.series()
        self.done(self.copy().id, 12)
        self.at(10, 0, 20)
        self.switch(recurring_enabled=False)
        self.act("series_update", id=series["id"], **{**FORM, "every": 2})
        self.assertEqual(self.active(series["id"]), [])
        self.assertEqual(self.series()["every"], 2)


class PauseResumeDeleteTests(PageHarness):
    def test_pause_keeps_the_active_copy_and_makes_no_new_ones(self) -> None:
        self.create()
        series = self.series()
        copy = self.copy()
        self.act("series_pause", id=series["id"])
        self.assertEqual(self.series()["paused"], 1)
        self.assertEqual(self.copy().id, copy.id)
        self.done(copy.id, 12)
        self.at(10, 0, 30)
        self.recurring.appear_tick(self.moment)
        self.assertEqual(self.active(series["id"]), [])

    def test_resume_completion_after_the_date_appears_today(self) -> None:
        self.create()
        series = self.series()
        self.done(self.copy().id, 12)
        self.act("series_pause", id=series["id"])
        self.at(10, 0, 20)
        self.act("series_resume", id=series["id"])
        self.assertEqual(self.series()["paused"], 0)
        copy = self.copy()
        self.assertEqual(copy.due_at, self.ts(20))
        self.assertEqual(len(self.store.pending_tasks()), 3)  # la copia y sus dos pasos, sin copias atrasadas

    def test_resume_fixed_does_not_create_past_dates(self) -> None:
        self.create(kind="weekdays", weekdays=[0], every=1, mode="")
        series = self.series()
        self.act("series_pause", id=series["id"])
        self.at(10, 0, 25)  # miércoles; pasó el lunes 16 y el 23
        self.act("series_resume", id=series["id"])
        stored = self.series()
        self.assertEqual((stored["paused"], stored["next_on"]), (0, "2026-11-30"))
        self.assertEqual(self.active(series["id"]), [])
        self.recurring.appear_tick(self.moment)
        self.assertEqual(self.active(series["id"]), [])

    def test_resume_on_the_day_makes_the_copy_without_alert(self) -> None:
        self.create(kind="weekdays", weekdays=[0], every=1, mode="", remind_at="08:00")
        series = self.series()
        self.act("series_pause", id=series["id"])
        self.at(10, 0, 23)  # lunes
        self.act("series_resume", id=series["id"])
        copy = self.copy()
        self.assertEqual((copy.due_at, copy.notified_at), (self.ts(23, 8), int(self.moment.timestamp())))

    def test_resume_with_active_copy_keeps_it(self) -> None:
        self.create()
        series = self.series()
        copy = self.copy()
        self.act("series_pause", id=series["id"])
        self.act("series_resume", id=series["id"])
        self.assertEqual([t.id for t in self.active(series["id"])], [copy.id])

    def test_delete_removes_series_and_unlinks_copies(self) -> None:
        self.create()
        series = self.series()
        self.done(self.copy().id, 12)
        self.at(10, 0, 20)
        self.recurring.appear_tick(self.moment)
        old, active = self.store.get_task(1), self.copy()
        self.act("series_delete", id=series["id"])
        self.assertEqual(self.store.series_list(), [])
        self.assertEqual(self.store.get_task(active.id).status, "pending")
        self.assertIsNone(self.store.get_task(active.id).series_id)
        self.assertEqual((old.status, self.store.get_task(old.id).series_id), ("done", None))
        with self.assertRaises(ValueError):
            self.act("series_delete", id=series["id"])


class CopyCancelTests(PageHarness):
    def test_once_cancels_and_the_series_goes_on(self) -> None:
        self.create()
        series = self.series()
        copy = self.copy()
        reply = self.act("copy_cancel", id=copy.id, scope="once")
        self.assertTrue(reply["ok"])
        task = self.store.get_task(copy.id)
        self.assertEqual((task.status, task.deleted_at), ("cancelled", None))
        self.assertEqual(self.series()["next_on"], "2026-11-13")
        self.assertEqual(self.store.get_series(series["id"])["id"], series["id"])

    def test_forever_cancels_and_removes_the_series(self) -> None:
        self.create()
        copy = self.copy()
        self.act("copy_cancel", id=copy.id, scope="forever")
        task = self.store.get_task(copy.id)
        self.assertEqual((task.status, task.deleted_at), ("cancelled", None))
        self.assertEqual(self.store.series_list(), [])

    def test_switch_off_and_paused_cancel_as_once(self) -> None:
        self.create()
        series = self.series()
        copy = self.copy()
        self.switch(recurring_enabled=False)
        self.act("copy_cancel", id=copy.id, scope="forever")
        self.assertEqual(self.store.get_task(copy.id).status, "cancelled")
        self.assertEqual(len(self.store.series_list()), 1)
        self.switch(recurring_enabled=True)
        self.at(10, 0, 20)
        self.recurring.appear_tick(self.moment)
        copy = self.copy()
        self.act("series_pause", id=series["id"])
        self.act("copy_cancel", id=copy.id, scope="forever")
        self.assertEqual(self.store.get_task(copy.id).status, "cancelled")
        self.assertEqual(len(self.store.series_list()), 1)

    def test_stale_or_invalid_requests_do_nothing(self) -> None:
        self.create()
        copy = self.copy()
        with self.assertRaises(ValueError):
            self.act("copy_cancel", id=copy.id, scope="otro")
        self.assertEqual(self.store.get_task(copy.id).status, "pending")
        self.done(copy.id, 11)
        with self.assertRaises(ValueError):
            self.act("copy_cancel", id=copy.id, scope="once")
        with self.assertRaises(ValueError):
            self.act("copy_cancel", id=999, scope="once")
        normal = self.store.add_task("Suelta", "casa", "media", None, "x", 0)
        with self.assertRaises(ValueError):
            self.act("copy_cancel", id=normal.id, scope="once")
        self.assertEqual(self.store.get_task(normal.id).status, "pending")


class QuestionExpiredTests(PageHarness):
    def test_only_answers_while_the_question_is_pending(self) -> None:
        self.create()
        self.assertEqual(self.act("question_expired"), {"ok": True, "message": ""})
        self.say("cancela", channel="page", name="cancel_task", task_id=self.copy().id)
        self.assertEqual(self.act("question_expired"), {"ok": True, "message": "No cancelé nada."})
        self.assertEqual(self.act("question_expired"), {"ok": True, "message": ""})
        self.assertEqual(self.copy().status, "pending")

    def test_a_question_of_another_channel_stays(self) -> None:
        self.create()
        self.say("cancela", channel="home", name="cancel_task", task_id=self.copy().id)
        self.assertEqual(self.act("question_expired")["message"], "")
        self.assertIsNotNone(self.question())


class PromptTests(unittest.TestCase):
    def test_prompt_explains_periodicity_without_new_schema_fields(self) -> None:
        prompt = build_intent_prompt(datetime(2026, 11, 10, 10, 0, tzinfo=TZ), [], None, ["casa"])
        self.assertIn("periodicidad", prompt)
        self.assertIn('"cada 5 días regar las plantas"', prompt)
        self.assertIn("insistas", prompt)
        self.assertNotIn("repitas el aviso", prompt)
        self.assertNotIn("dejar de repetir", prompt)
        self.assertEqual(
            set(INTENT_SCHEMA["properties"]),
            {"intent", "title", "date", "time", "relative_minutes", "category", "urgency", "task_id",
             "repeat_minutes", "subtasks", "deadline_date", "deadline_time"},
        )


if __name__ == "__main__":
    unittest.main()


class WiringTests(CoreHarness):
    """Las piezas conectadas como en `__main__.py` (SQLite en memoria y modelo falso)."""

    def setUp(self) -> None:
        from hermes import __main__ as entry
        from hermes.dayplan import DayPlan
        from hermes.search import Everything
        from hermes.taskedit import TaskEditor

        super().setUp()
        self.entry = entry
        self.switch(repeat_quiet_start=time(22, 0), repeat_quiet_end=time(6, 0))
        self.sent: list[str] = []
        self.scheduler = Scheduler(
            self.store, self.assistant, self.config, lambda text, buttons=None: self.sent.append(text),
            now=lambda: self.moment,
        )
        self.editor = TaskEditor(self.assistant)
        self.planner = DayPlan(self.store, self.config, lambda: self.moment, Reply)
        self.everything = Everything(self.store, self.config, lambda: self.moment, Reply, None)
        # CoreHarness ya engancha create/finish/mark a mano; aquí manda solo la función de `__main__`.
        self.assistant.create_hooks.clear()
        self.assistant.finish_hooks.clear()
        self.assistant.task_mark = None
        self.entry.connect_recurring(
            self.recurring, self.assistant, self.scheduler, self.editor, self.planner, self.everything
        )

    def test_phrase_creates_series_and_scheduler_brings_the_copy(self) -> None:
        self.say("cada lunes sacar la basura", title="Sacar la basura")
        series = self.series()
        self.assertEqual(series["next_on"], "2026-11-16")
        self.at(0, 5, day=16)
        self.scheduler.tick()
        copy = self.active(series["id"])[0]
        self.assertEqual((copy.title, copy.series_id), ("Sacar la basura", series["id"]))

    def test_button_cancels_the_copy_once(self) -> None:
        series = self.make()
        copy = self.active(series["id"])[0]
        reply = self.say("cancela", name="cancel_task", task_id=copy.id)
        self.assertEqual(reply.buttons[0][0], ("Solo esta vez", f"rcancel1:{copy.id}"))
        self.assertEqual(self.store.get_task(copy.id).status, "pending")
        self.assistant.handle_button(f"rcancel1:{copy.id}")
        self.assertEqual(self.store.get_task(copy.id).status, "cancelled")

    def test_tasks_source_brings_recurring_and_series_actions_reach_the_editor(self) -> None:
        self.make()
        data = self.entry.tasks_with_recurring(self.store, self.config, self.recurring)
        self.assertIn("recurring", data)
        self.assertEqual(len(data["recurring"]["series"]), 1)
        sid = data["recurring"]["series"][0]["id"]
        self.editor.apply({"action": "series_pause", "id": sid})
        self.assertEqual(self.store.get_series(sid)["paused"], 1)

    def test_marks_reopen_and_answer_are_connected(self) -> None:
        series = self.make()
        copy = self.active(series["id"])[0]
        self.assertIn("🔁", self.assistant.task_mark(copy))
        self.assertEqual(self.everything.mark, self.recurring.task_mark)
        self.assertEqual(self.planner.mark, self.recurring.task_mark)
        self.assertIn(self.recurring.on_reopened, self.editor.reopen_hooks)
        self.assertIs(self.editor.recurring, self.recurring)
        self.assertIn(self.recurring.answer_hook, self.assistant.answer_hooks)
        self.assertIn(self.recurring.appear_tick, self.scheduler.always_ticks)
        self.assertIn(self.recurring.message_tick, self.scheduler.extra_ticks)

    def test_without_scheduler_nothing_is_hooked_to_it(self) -> None:
        other = Scheduler(self.store, self.assistant, self.config, lambda *_: None, now=lambda: self.moment)
        self.entry.connect_recurring(self.recurring, self.assistant, None, self.editor, self.planner, self.everything)
        self.assertEqual((other.always_ticks, other.extra_ticks), ([], []))
