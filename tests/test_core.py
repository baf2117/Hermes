import dataclasses
import os
import sqlite3
import tempfile
import unittest
from datetime import datetime, time, timedelta, timezone
from pathlib import Path

from hermes.assistant import Assistant, Reply
from hermes.config import DEFAULT_CATEGORIES, Config
from hermes.llm import LLMError
from hermes.scheduler import SUMMARY_KEY, Scheduler, summary_hour
from hermes.store import Store
from hermes.telegram import TelegramBot

TZ = timezone(timedelta(hours=-6))
OWNER = 111


def intent(name, **fields):
    data = dict.fromkeys(("title", "date", "time", "relative_minutes", "category", "urgency", "task_id"))
    data.update(intent=name, **fields)
    return data


class FakeLLM:
    def __init__(self):
        self.next = None
        self.fail = False

    def interpret(self, *_):
        if self.fail:
            raise LLMError("caído")
        return self.next

    def reply(self, *_):
        return "hola"


class FakeTranscriber:
    def __init__(self, text="", error=None):
        self.text = text
        self.error = error

    def transcribe(self, path):
        if self.error:
            raise self.error
        return self.text


class Harness(unittest.TestCase):
    def setUp(self):
        self.moment = datetime(2026, 11, 10, 10, 0, tzinfo=TZ)  # martes
        self.config = Config(
            telegram_token="x", allowed_chat_id=OWNER, ollama_url="", ollama_model="",
            db_path=":memory:", log_path="", summary_time=time(7, 30),
            default_task_time=time(9, 0), categories=DEFAULT_CATEGORIES,
            evening_time=None, weekly_time=None,  # Los cierres de día y de semana tienen sus propias pruebas.
        )
        self.store = Store(":memory:")
        self.llm = FakeLLM()
        self.assistant = Assistant(self.store, self.llm, self.config, now=lambda: self.moment)
        self.sent = []
        self.send_fails = False
        self.scheduler = Scheduler(self.store, self.assistant, self.config, self._send, now=lambda: self.moment)
        self.store.kv_set("last_summary_date", "2026-11-10")

    def _send(self, text, buttons):
        if self.send_fails:
            raise OSError("sin red")
        self.sent.append(text)

    def say(self, text, **fields):
        self.llm.next = intent(fields.pop("name", "create_task"), **fields)
        return self.assistant.handle_text(text)


class TaskTests(Harness):
    def test_create_with_date_and_time(self):
        reply = self.say("x", title="Pagar", date="2026-11-13", time="15:00", category="finanzas", urgency="alta")
        task = self.store.pending_tasks()[0]
        self.assertEqual((task.category, task.urgency), ("finanzas", "alta"))
        self.assertEqual(task.due_at, int(datetime(2026, 11, 13, 15, 0, tzinfo=TZ).timestamp()))
        self.assertIn("viernes 13 nov, 15:00", reply.text)

    def test_invalid_category_and_urgency_fall_back(self):
        self.say("x", title="A", category="inventada", urgency="extrema")
        task = self.store.pending_tasks()[0]
        self.assertEqual((task.category, task.urgency), ("personal", "media"))

    def test_relative_minutes(self):
        self.say("x", title="A", relative_minutes=20)
        self.assertEqual(self.store.pending_tasks()[0].due_at, int((self.moment + timedelta(minutes=20)).timestamp()))

    def test_past_datetime_saved_without_reminder(self):
        reply = self.say("x", title="A", date="2026-11-09", time="10:00")
        self.assertIsNone(self.store.pending_tasks()[0].due_at)
        self.assertIn("ya pasó", reply.text)

    def test_garbage_date_saved_without_reminder(self):
        self.say("x", title="A", date="el viernes", time="tarde")
        self.assertIsNone(self.store.pending_tasks()[0].due_at)

    def test_time_only_rolls_to_tomorrow_when_passed(self):
        self.say("x", title="A", time="08:00")
        self.assertEqual(self.store.pending_tasks()[0].due_at, int(datetime(2026, 11, 11, 8, 0, tzinfo=TZ).timestamp()))

    def test_date_only_today_after_default_time(self):
        self.say("hoy", title="A", date="2026-11-10")
        self.assertEqual(self.store.pending_tasks()[0].due_at, int((self.moment + timedelta(hours=1)).timestamp()))

    def test_invented_date_is_dropped_when_message_mentions_no_time(self):
        self.say("comprar grillos para los geckos", title="Comprar grillos", date="2026-11-10")
        self.assertIsNone(self.store.pending_tasks()[0].due_at)

    def test_date_is_kept_when_message_mentions_a_day(self):
        self.say("pagar el viernes", title="Pagar", date="2026-11-13")
        self.assertIsNotNone(self.store.pending_tasks()[0].due_at)

    def test_edit_applies_only_to_last_task_and_only_changed_fields(self):
        self.say("x", title="Primera", category="casa")
        self.say("x", title="Segunda", category="casa", date="2026-11-13", time="09:00")
        self.say("mejor trabajo", name="edit_task", category="trabajo")
        by_title = {t.title: t for t in self.store.pending_tasks()}
        self.assertEqual(by_title["Primera"].category, "casa")
        self.assertEqual(by_title["Segunda"].category, "trabajo")
        self.assertIsNotNone(by_title["Segunda"].due_at)

    def test_edit_failed_date_leaves_task_unchanged(self):
        self.say("x", title="A", date="2026-11-13", time="09:00")
        before = self.store.pending_tasks()[0].due_at
        reply = self.say("x", name="edit_task", date="2026-01-01", time="09:00")
        self.assertEqual(self.store.pending_tasks()[0].due_at, before)
        self.assertIn("No la cambié", reply.text)

    def test_complete_requires_a_valid_pending_id(self):
        self.say("x", title="A")
        self.say("ya", name="complete_task", task_id=None)
        self.say("ya", name="complete_task", task_id=999)
        self.assertEqual(len(self.store.pending_tasks()), 1)
        task_id = self.store.pending_tasks()[0].id
        self.say("ya", name="complete_task", task_id=task_id)
        self.assertEqual(self.store.pending_tasks(), [])

    def test_llm_down_keeps_the_message_as_a_task(self):
        self.llm.fail = True
        reply = self.assistant.handle_text("comprar sustrato")
        self.assertEqual(self.store.pending_tasks()[0].title, "comprar sustrato")
        self.assertIn("no respondió", reply.text)

    def test_chat_does_not_create_tasks(self):
        self.say("hola", name="chat")
        self.assertEqual(self.store.pending_tasks(), [])

    def test_commands(self):
        self.say("x", title="A")
        task_id = self.store.pending_tasks()[0].id
        self.assertIn("A", self.assistant.handle_text("/tareas").text)
        self.assertIn("número", self.assistant.handle_text("/hecho").text)
        self.assistant.handle_text(f"/borrar {task_id}")
        self.assertEqual(self.store.pending_tasks(), [])

    def test_messages_are_logged(self):
        self.say("hola", name="chat")
        self.assertEqual(self.store.recent_messages(5), [("user", "hola"), ("hermes", "hola")])


class ReminderTests(Harness):
    def advance(self, **delta):
        self.moment += timedelta(**delta)

    def test_fires_once(self):
        self.say("x", title="Luz", relative_minutes=5)
        self.scheduler.tick()
        self.assertEqual(self.sent, [])
        self.advance(minutes=5)
        self.scheduler.tick()
        self.scheduler.tick()
        self.assertEqual(len(self.sent), 1)
        self.assertNotIn("Atrasado", self.sent[0])

    def test_failed_send_is_retried(self):
        self.say("x", title="Luz", relative_minutes=5)
        self.advance(minutes=5)
        self.send_fails = True
        self.scheduler.tick()
        self.send_fails = False
        self.scheduler.tick()
        self.assertEqual(len(self.sent), 1)

    def test_late_reminder_after_downtime_is_marked(self):
        self.say("x", title="Luz", relative_minutes=5)
        self.advance(hours=8)
        self.scheduler.tick()
        self.assertIn("Atrasado", self.sent[0])

    def test_done_task_does_not_fire(self):
        self.say("x", title="Luz", relative_minutes=5)
        self.assistant.handle_text(f"/hecho {self.store.pending_tasks()[0].id}")
        self.advance(minutes=10)
        self.scheduler.tick()
        self.assertEqual(self.sent, [])

    def test_snooze_fires_again(self):
        self.say("x", title="Luz", relative_minutes=5)
        self.advance(minutes=5)
        self.scheduler.tick()
        self.assistant.handle_button(f"snooze:{self.store.pending_tasks()[0].id}")
        self.scheduler.tick()
        self.assertEqual(len(self.sent), 1)
        self.advance(hours=1)
        self.scheduler.tick()
        self.assertEqual(len(self.sent), 2)

    def test_tomorrow_button(self):
        self.say("x", title="Luz", relative_minutes=5)
        self.assistant.handle_button(f"tomorrow:{self.store.pending_tasks()[0].id}")
        self.assertEqual(self.store.pending_tasks()[0].due_at, int(datetime(2026, 11, 11, 9, 0, tzinfo=TZ).timestamp()))

    def test_button_on_finished_task(self):
        self.say("x", title="Luz")
        task_id = self.store.pending_tasks()[0].id
        self.assistant.handle_button(f"done:{task_id}")
        self.assertIn("ya no está", self.assistant.handle_button(f"done:{task_id}").text)

    def test_summary_once_per_day_with_catch_up(self):
        self.store.kv_set("last_summary_date", "2026-11-09")
        self.moment = datetime(2026, 11, 10, 7, 0, tzinfo=TZ)
        self.scheduler.tick()
        self.assertEqual(self.sent, [])
        self.moment = datetime(2026, 11, 10, 12, 0, tzinfo=TZ)  # arranca tarde
        self.scheduler.tick()
        self.scheduler.tick()
        self.assertEqual(len(self.sent), 1)
        self.assertIn("martes 10 nov", self.sent[0])

    def test_summary_on_saves_its_hour(self):
        self.store.kv_set("last_summary_date", "2026-11-09")
        self.scheduler.tick()
        self.assertEqual(len(self.sent), 1)
        self.assertEqual(self.store.kv_get("summary_last_time"), "07:30")
        self.assertEqual(summary_hour(self.config, self.store), time(7, 30))

    def test_summary_off_is_not_sent_even_late_but_is_marked(self):
        self.scheduler.config = dataclasses.replace(self.config, summary_enabled=False)
        self.store.kv_set("last_summary_date", "2026-11-09")
        self.moment = datetime(2026, 11, 10, 7, 0, tzinfo=TZ)
        self.scheduler.tick()
        self.assertEqual(self.store.kv_get(SUMMARY_KEY), "2026-11-09")  # Antes de la hora: aún no.
        self.moment = datetime(2026, 11, 10, 12, 0, tzinfo=TZ)  # Arranca tarde.
        self.scheduler.tick()
        self.assertEqual(self.sent, [])
        self.assertEqual(self.store.kv_get(SUMMARY_KEY), "2026-11-10")

    def test_summary_hour_when_off_is_the_last_one_or_0730(self):
        off = dataclasses.replace(self.config, summary_enabled=False, summary_time=time(7, 30))
        self.assertEqual(summary_hour(off, self.store), time(7, 30))  # Nunca hubo una.
        self.store.kv_set("summary_last_time", "08:15")
        self.assertEqual(summary_hour(off, self.store), time(8, 15))
        on = dataclasses.replace(self.config, summary_time=time(6, 0))
        self.assertEqual(summary_hour(on, self.store), time(6, 0))
        self.store.kv_set("summary_last_time", "basura")
        self.assertEqual(summary_hour(off, self.store), time(7, 30))

    def test_summary_off_uses_the_last_hour_and_turning_on_again_uses_the_new_one(self):
        on = dataclasses.replace(self.config, summary_time=time(8, 15))
        self.scheduler.config = on
        self.store.kv_set("last_summary_date", "2026-11-09")
        self.moment = datetime(2026, 11, 10, 9, 0, tzinfo=TZ)
        self.scheduler.tick()
        self.assertEqual(self.store.kv_get("summary_last_time"), "08:15")
        off = dataclasses.replace(on, summary_enabled=False, summary_time=time(7, 30))
        self.scheduler.config = off
        self.assertEqual(summary_hour(off, self.store), time(8, 15))
        self.moment = datetime(2026, 11, 11, 8, 0, tzinfo=TZ)
        self.scheduler.tick()
        self.assertEqual(self.store.kv_get(SUMMARY_KEY), "2026-11-10")  # 08:00 < 08:15.
        self.moment = datetime(2026, 11, 11, 8, 20, tzinfo=TZ)
        self.scheduler.tick()
        self.assertEqual(self.store.kv_get(SUMMARY_KEY), "2026-11-11")
        self.assertEqual(len(self.sent), 1)  # Solo el de cuando estaba encendido.
        self.scheduler.config = dataclasses.replace(on, summary_time=time(9, 30))
        self.moment = datetime(2026, 11, 12, 9, 0, tzinfo=TZ)
        self.scheduler.tick()
        self.assertEqual(len(self.sent), 1)  # Encendido con 09:30: todavía no.
        self.moment = datetime(2026, 11, 12, 9, 30, tzinfo=TZ)
        self.scheduler.tick()
        self.assertEqual(len(self.sent), 2)

    def test_summary_groups_overdue_today_and_urgent(self):
        self.say("x", title="Hoy", date="2026-11-10", time="18:00")
        self.say("x", title="Urgente", urgency="alta")
        self.say("x", title="Luego", date="2026-11-20", time="18:00")
        summary = self.assistant.build_summary()
        self.assertIn("Hoy", summary)
        self.assertIn("Urgente", summary)
        self.assertNotIn("Luego", summary)


class SubtaskTests(Harness):
    def setUp(self):
        super().setUp()
        self.say("x", title="Mudanza", category="casa", subtasks=["Empacar libros", "Contratar flete"])
        self.parent = next(t for t in self.store.pending_tasks() if t.title == "Mudanza")

    def children(self, status=None):
        return {t.title: t for t in self.store.subtasks(self.parent.id, status)}

    def test_created_with_steps_inheriting_category(self):
        children = self.children()
        self.assertEqual(set(children), {"Empacar libros", "Contratar flete"})
        self.assertEqual({t.category for t in children.values()}, {"casa"})

    def test_listing_nests_steps(self):
        text = self.assistant.handle_text("/tareas").text
        self.assertLess(text.index("Mudanza"), text.index("↳"))
        self.assertEqual(text.count("Mudanza"), 1)

    def test_completing_last_step_completes_parent(self):
        first, second = self.children().values()
        reply = self.assistant.handle_text(f"/hecho {first.id}")
        self.assertIn("Quedan 1", reply.text)
        self.assertEqual(self.store.get_task(self.parent.id).status, "pending")
        reply = self.assistant.handle_text(f"/hecho {second.id}")
        self.assertIn("terminaste «Mudanza»", reply.text)
        self.assertEqual(self.store.get_task(self.parent.id).status, "done")

    def test_model_picking_parent_for_a_named_step_completes_only_the_step(self):
        self.say("ya contraté el flete", name="complete_task", task_id=self.parent.id)
        self.assertEqual(self.store.get_task(self.parent.id).status, "pending")
        self.assertEqual(self.children()["Contratar flete"].status, "done")
        self.assertEqual(self.children()["Empacar libros"].status, "pending")

    def test_finishing_the_whole_task_by_name_still_works(self):
        self.say("ya terminé la mudanza", name="complete_task", task_id=self.parent.id)
        self.assertEqual(self.store.get_task(self.parent.id).status, "done")

    def test_prompt_marks_steps(self):
        from hermes.llm import build_intent_prompt
        prompt = build_intent_prompt(self.moment, self.store.pending_tasks(), None, DEFAULT_CATEGORIES)
        self.assertIn(f"(paso de la tarea id {self.parent.id})", prompt)

    def test_cancelling_all_steps_does_not_complete_parent(self):
        for child in self.children().values():
            self.assistant.handle_text(f"/borrar {child.id}")
        self.assertEqual(self.store.get_task(self.parent.id).status, "pending")

    def test_finishing_parent_finishes_pending_steps(self):
        reply = self.assistant.handle_text(f"/hecho {self.parent.id}")
        self.assertIn("2 subtareas", reply.text)
        self.assertEqual(self.children("pending"), {})

    def test_cancelling_parent_cancels_steps(self):
        self.assistant.handle_text(f"/borrar {self.parent.id}")
        self.assertEqual({t.status for t in self.children().values()}, {"cancelled"})

    def test_add_steps_to_existing_task(self):
        self.say("agrega a la mudanza cambiar dirección", name="add_subtasks", task_id=self.parent.id,
                 subtasks=["Cambiar dirección"])
        self.assertIn("Cambiar dirección", self.children())

    def test_steps_of_a_step_go_to_the_parent(self):
        child = self.children()["Empacar libros"]
        self.say("x", name="add_subtasks", task_id=child.id, subtasks=["Comprar cajas"])
        self.assertIn("Comprar cajas", self.children())

    def test_step_named_in_text_without_id(self):
        self.say("agrega a la mudanza: desconectar internet", name="add_subtasks", subtasks=["Desconectar internet"])
        self.assertIn("Desconectar internet", self.children())

    def test_steps_are_cleaned(self):
        from hermes.assistant import clean_subtasks
        self.assertEqual(clean_subtasks(["a", " a ", "", 5, None, "b"]), ["a", "b"])
        self.assertEqual(len(clean_subtasks(["x" + str(i) for i in range(40)])), 15)
        self.assertEqual(clean_subtasks("no lista"), [])

    def test_command(self):
        reply = self.assistant.handle_text(f"/sub {self.parent.id} comprar cajas")
        self.assertIn("Agregué 1 paso", reply.text)
        self.assertIn("comprar cajas", self.children())
        self.assertIn("Uso", self.assistant.handle_text("/sub").text)

    def test_existing_database_gets_parent_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "h.db"
            conn = sqlite3.connect(path)
            conn.executescript(
                "CREATE TABLE tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, category TEXT NOT NULL,"
                " urgency TEXT NOT NULL, due_at INTEGER, status TEXT NOT NULL DEFAULT 'pending', notified_at INTEGER,"
                " source_text TEXT, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL, completed_at INTEGER);"
            )
            conn.close()
            store = Store(path)
            parent = store.add_task("P", "casa", "media", None, "x", 1)
            store.add_task("H", "casa", "media", None, "x", 1, parent_id=parent.id)
            self.assertEqual(len(store.subtasks(parent.id)), 1)
            store._conn.close()


class RepeatTests(Harness):
    def setUp(self):
        super().setUp()
        self.moment = datetime(2026, 11, 10, 11, 0, tzinfo=TZ)  # fuera del horario de pausa

    def create_repeating(self, minutes=30, **fields):
        self.say("x", title="Medicina", relative_minutes=5, repeat_minutes=minutes, **fields)
        return self.store.pending_tasks()[0]

    def advance(self, **delta):
        self.moment += timedelta(**delta)
        self.scheduler.tick()

    def test_repeats_every_interval_until_done(self):
        task = self.create_repeating(30)
        self.advance(minutes=5)
        self.advance(minutes=29)
        self.assertEqual(len(self.sent), 1)
        self.advance(minutes=1)
        self.assertEqual(len(self.sent), 2)
        self.assertIn("Sigue pendiente", self.sent[1])
        self.assistant.handle_button(f"done:{task.id}")
        self.advance(minutes=31)
        self.assertEqual(len(self.sent), 2)

    def test_cancelled_task_stops_repeating(self):
        task = self.create_repeating(30)
        self.advance(minutes=5)
        self.assistant.handle_text(f"/borrar {task.id}")
        self.advance(minutes=31)
        self.assertEqual(len(self.sent), 1)

    def test_quiet_hours_pause_and_resume_at_end(self):
        self.moment = datetime(2026, 11, 10, 19, 50, tzinfo=TZ)
        self.create_repeating(30)
        self.advance(minutes=5)  # 19:55, primer aviso
        self.assertEqual(len(self.sent), 1)
        self.advance(minutes=35)  # 20:30, pausa
        self.store.kv_set("last_summary_date", "2026-11-11")  # Sin el resumen del día siguiente.
        self.moment = datetime(2026, 11, 11, 10, 29, tzinfo=TZ)
        self.scheduler.tick()
        self.assertEqual(len(self.sent), 1)
        self.moment = datetime(2026, 11, 11, 10, 30, tzinfo=TZ)
        self.scheduler.tick()
        self.assertEqual(len(self.sent), 2)

    def test_first_reminder_is_not_silenced_at_night(self):
        self.moment = datetime(2026, 11, 10, 21, 0, tzinfo=TZ)
        self.create_repeating(30)
        self.advance(minutes=5)
        self.assertEqual(len(self.sent), 1)

    def test_non_repeating_task_fires_once(self):
        self.say("x", title="Una vez", relative_minutes=5)
        self.advance(minutes=5)
        self.advance(hours=3)
        self.assertEqual(len(self.sent), 1)

    def test_snooze_restarts_the_cycle(self):
        task = self.create_repeating(30)
        self.advance(minutes=5)
        self.assistant.handle_button(f"snooze:{task.id}")
        self.advance(minutes=31)
        self.assertEqual(len(self.sent), 1)
        self.advance(minutes=30)
        self.assertEqual(len(self.sent), 2)

    def test_interval_parsed_from_text_when_model_misses_it(self):
        self.say("recuérdame regar las plantas cada media hora", title="Regar las plantas")
        task = self.store.pending_tasks()[0]
        self.assertEqual(task.repeat_minutes, 30)
        self.assertEqual(task.due_at, int(self.moment.timestamp()))

    def test_parsing_variants(self):
        from hermes.assistant import repeat_in_text
        self.assertEqual(repeat_in_text("cada 45 minutos"), 45)
        self.assertEqual(repeat_in_text("cada hora"), 60)
        self.assertEqual(repeat_in_text("cada dos horas"), 120)
        self.assertEqual(repeat_in_text("repítelo cada 1 min"), 5)
        self.assertEqual(repeat_in_text("deja de repetirlo"), 0)
        for text in ("ya no me repitas lo de la tierra", "no me lo repitas", "ya no me insistas", "no lo repitas más"):
            self.assertEqual(repeat_in_text(text), 0, text)
        self.assertIsNone(repeat_in_text("en 30 minutos"))
        self.assertIsNone(repeat_in_text("cada lunes"))

    def test_edit_adds_and_removes_repetition(self):
        self.say("x", title="Llamar", relative_minutes=60)
        self.say("que me lo repitas cada hora", name="edit_task")
        self.assertEqual(self.store.pending_tasks()[0].repeat_minutes, 60)
        self.say("ya no lo repitas", name="edit_task")
        self.assertIsNone(self.store.pending_tasks()[0].repeat_minutes)

    def test_stop_repeating_never_cancels_even_if_model_says_so(self):
        task = self.create_repeating(30)
        self.say("ya no me repitas lo de la medicina", name="cancel_task", task_id=task.id, repeat_minutes=0)
        current = self.store.get_task(task.id)
        self.assertEqual(current.status, "pending")
        self.assertIsNone(current.repeat_minutes)

    def test_stop_repeating_finds_the_named_task(self):
        self.create_repeating(30)
        self.say("x", title="Pagar la luz", relative_minutes=60, repeat_minutes=60)
        self.say("deja de repetir lo de la medicina", name="chat")
        by_title = {t.title: t for t in self.store.pending_tasks()}
        self.assertIsNone(by_title["Medicina"].repeat_minutes)
        self.assertEqual(by_title["Pagar la luz"].repeat_minutes, 60)

    def test_command(self):
        self.say("x", title="Llamar", relative_minutes=60)
        task_id = self.store.pending_tasks()[0].id
        reply = self.assistant.handle_text(f"/insistir {task_id} 30")
        self.assertIn("🔔 cada 30 min", reply.text)
        self.assertNotIn("🔁", reply.text)
        self.assistant.handle_text(f"/insistir {task_id} 0")
        self.assertIsNone(self.store.pending_tasks()[0].repeat_minutes)
        self.assertEqual(
            self.assistant.handle_text("/insistir").text,
            "Uso: /insistir 3 30 (tarea 3, cada 30 minutos). Con 0 dejo de insistir.",
        )

    def test_repetir_is_an_alias_of_insistir(self):
        self.say("x", title="Llamar", relative_minutes=60)
        task_id = self.store.pending_tasks()[0].id
        reply = self.assistant.handle_text(f"/repetir {task_id} 30")
        self.assertIn("🔔 cada 30 min", reply.text)
        self.assertEqual(self.store.pending_tasks()[0].repeat_minutes, 30)
        self.assistant.handle_text(f"/repetir {task_id} 0")
        self.assertIsNone(self.store.pending_tasks()[0].repeat_minutes)
        self.assertEqual(self.assistant.handle_text("/repetir").text, self.assistant.handle_text("/insistir").text)
        self.assertEqual(
            self.assistant.handle_text("/repetir 99 30").text, self.assistant.handle_text("/insistir 99 30").text
        )

    def test_help_shows_insistir_and_not_repetir(self):
        from hermes.assistant import HELP_TEXT
        self.assertIn(
            "/insistir 3 30: te insisto con el aviso de la tarea 3 cada 30 min hasta que esté hecha (0 lo detiene)",
            HELP_TEXT,
        )
        self.assertNotIn("/repetir", HELP_TEXT)
        self.assertIn("/insistir", self.assistant.handle_text("/ayuda").text)

    def test_insist_reminder_uses_bell_and_normal_one_keeps_alarm_clock(self):
        task = self.create_repeating(30)
        now = self.moment
        again = self.assistant.reminder_text(task, now, repeated=True)
        self.assertTrue(again.startswith("🔔 Sigue pendiente:"))
        self.assertIn("Te insisto cada 30 min hasta que lo marques como hecho.", again)
        normal = self.assistant.reminder_text(task, now)
        self.assertTrue(normal.startswith("⏰"))
        self.assertNotIn("🔔", normal)

    def test_scheduler_insist_message_uses_bell(self):
        self.create_repeating(30)
        self.advance(minutes=5)
        self.advance(minutes=30)
        self.assertTrue(self.sent[0].startswith("⏰"))
        self.assertTrue(self.sent[1].startswith("🔔 Sigue pendiente:"))
        self.assertIn("Te insisto cada 30 min", self.sent[1])

    def test_no_insist_text_says_repetir(self):
        from hermes import spoken
        from hermes.assistant import HELP_TEXT
        task = self.create_repeating(30)
        texts = [
            HELP_TEXT,
            self.assistant.reminder_text(task, self.moment, repeated=True),
            self.assistant.handle_text("/insistir").text,
            self.assistant.handle_text(f"/insistir {task.id} 45").text,
            self.assistant.handle_text(f"/insistir {task.id} 0").text,
            self.say("deja de insistir", name="chat").text,
            spoken.created(task, self.moment),
        ]
        for text in texts:
            for forbidden in ("repetir", "repito", "repite", "se repite", "🔁"):
                self.assertNotIn(forbidden, text.lower().replace("/repetir", ""), text)

    def test_stop_insisting_without_a_task_says_how(self):
        reply = self.say("deja de insistir", name="chat")
        self.assertEqual(reply.text, "No sé en qué tarea dejar de insistir. Usa /insistir con su número y 0.")

    def test_insist_phrases_are_understood(self):
        from hermes.assistant import repeat_in_text
        self.assertEqual(repeat_in_text("repítemelo cada 30 min"), 30)
        self.assertEqual(repeat_in_text("recuérdamelo cada hora hasta que lo haga"), 60)
        self.assertEqual(repeat_in_text("insísteme cada 30 min"), 30)
        for text in ("deja de repetir", "no me lo repitas", "deja de insistir"):
            self.assertEqual(repeat_in_text(text), 0, text)

    def test_insist_phrase_creates_and_stops(self):
        self.say("recuérdame regar las plantas e insísteme cada 30 min", title="Regar las plantas")
        task = self.store.pending_tasks()[0]
        self.assertEqual(task.repeat_minutes, 30)
        self.say("deja de insistir con lo de las plantas", name="chat")
        self.assertIsNone(self.store.pending_tasks()[0].repeat_minutes)

    def test_legacy_task_with_repeat_minutes_keeps_insisting_and_respects_quiet_hours(self):
        # Tarea guardada antes de la spec: solo existe repeat_minutes (sin renombrar).
        now = int(self.moment.timestamp())
        task = self.store.add_task("Antigua", "casa", "media", now - 3600, "x", now - 7200, 30)
        self.store.update_task(task.id, now - 3600, notified_at=now - 3600)
        self.scheduler.tick()
        self.assertEqual(len(self.sent), 1)
        self.assertTrue(self.sent[0].startswith("🔔 Sigue pendiente:"))
        # Con el horario de descanso (HERMES_REPEAT_QUIET) que cubre la hora, no insiste.
        from dataclasses import replace
        quiet = replace(self.config, repeat_quiet_start=time(10, 0), repeat_quiet_end=time(14, 0))
        sched = Scheduler(self.store, self.assistant, quiet, self._send, now=lambda: self.moment + timedelta(hours=1))
        sched.tick()
        self.assertEqual(len(self.sent), 1)

    def test_existing_database_gets_the_new_column(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "h.db"
            conn = sqlite3.connect(path)
            conn.executescript(
                "CREATE TABLE tasks (id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, category TEXT NOT NULL,"
                " urgency TEXT NOT NULL, due_at INTEGER, status TEXT NOT NULL DEFAULT 'pending', notified_at INTEGER,"
                " source_text TEXT, created_at INTEGER NOT NULL, updated_at INTEGER NOT NULL, completed_at INTEGER);"
                "INSERT INTO tasks (title, category, urgency, created_at, updated_at) VALUES ('vieja', 'casa', 'media', 1, 1);"
            )
            conn.close()
            store = Store(path)
            self.assertIsNone(store.pending_tasks()[0].repeat_minutes)
            store._conn.close()


class UrgencyTests(Harness):
    def setUp(self):
        super().setUp()
        self.say("x", title="Agregar tierra a los terrarios", category="reptiles")
        self.say("x", title="Cambiar las url de infile", category="trabajo")
        self.say("x", title="Pagar la luz", category="finanzas")
        self.llm.next = intent("chat")

    def urgency_of(self, title):
        return next(t.urgency for t in self.store.pending_tasks() if t.title.startswith(title))

    def test_misread_order_still_marks_the_named_task(self):
        reply = self.assistant.handle_text("¿Cuál es la tarea de agregar tierra? ¿Tiene que ser urgente?")
        self.assertEqual(self.urgency_of("Agregar tierra"), "alta")
        self.assertEqual(self.urgency_of("Pagar la luz"), "media")
        self.assertIn("Corregida", reply.text)

    def test_lowering_urgency(self):
        self.assistant.handle_text("lo de las url de infile no es urgente")
        self.assertEqual(self.urgency_of("Cambiar las url"), "baja")

    def test_accents_do_not_matter(self):
        self.assistant.handle_text("pon URGENTE lo de pagar la luz")
        self.assertEqual(self.urgency_of("Pagar la luz"), "alta")

    def test_without_a_named_task_it_stays_a_conversation(self):
        self.assertEqual(self.assistant.handle_text("todo es urgente hoy").text, "hola")
        self.assertEqual({t.urgency for t in self.store.pending_tasks()}, {"media"})

    def test_ambiguous_match_changes_nothing(self):
        self.store.add_task("Comprar tierra para macetas", "casa", "media", None, "x", 1)
        self.assistant.handle_text("lo de la tierra es urgente")
        self.assertEqual({t.urgency for t in self.store.pending_tasks()}, {"media"})

    def test_model_intent_is_respected_when_it_already_understood(self):
        task_id = next(t.id for t in self.store.pending_tasks() if t.title.startswith("Pagar"))
        self.llm.next = intent("edit_task", task_id=task_id, urgency="alta")
        self.assistant.handle_text("la de pagar ponla urgente")
        self.assertEqual(self.urgency_of("Pagar la luz"), "alta")

    def test_command(self):
        task_id = next(t.id for t in self.store.pending_tasks() if t.title.startswith("Pagar"))
        self.assistant.handle_text(f"/urgente {task_id}")
        self.assertEqual(self.urgency_of("Pagar la luz"), "alta")
        self.assertIn("número", self.assistant.handle_text("/urgente").text)
        self.assertIn("No identifiqué", self.assistant.handle_text("/urgente 999").text)


class BulkCancelTests(Harness):
    def setUp(self):
        super().setUp()
        self.say("x", title="Uno")
        self.say("x", title="Dos")

    def ask(self):
        return self.assistant.handle_text("Puedes cancelar los pendientes que tenga próximamente.")

    def test_asks_before_cancelling_anything(self):
        reply = self.ask()
        self.assertIn("¿Cancelo estas 2 tareas?", reply.text)
        self.assertEqual(len(self.store.pending_tasks()), 2)

    def test_yes_cancels_all(self):
        self.ask()
        reply = self.assistant.handle_text("Sí.")
        self.assertEqual(self.store.pending_tasks(), [])
        self.assertIn("Cancelé 2", reply.text)

    def test_no_keeps_them(self):
        self.ask()
        self.assertIn("no cancelé", self.assistant.handle_text("no").text)
        self.assertEqual(len(self.store.pending_tasks()), 2)

    def test_confirmation_expires(self):
        self.ask()
        self.moment += timedelta(minutes=6)
        self.llm.next = intent("chat")
        self.assistant.handle_text("sí")
        self.assertEqual(len(self.store.pending_tasks()), 2)

    def test_another_message_clears_the_request(self):
        self.ask()
        self.llm.next = intent("chat")
        self.assistant.handle_text("cómo estás")
        self.assistant.handle_text("sí")
        self.assertEqual(len(self.store.pending_tasks()), 2)

    def test_task_created_after_asking_is_not_cancelled(self):
        self.ask()
        now = int(self.moment.timestamp())
        self.store.add_task("Nueva", "casa", "media", None, "x", now)
        self.assistant.handle_text("sí")
        self.assertEqual([t.title for t in self.store.pending_tasks()], ["Nueva"])

    def test_buttons(self):
        reply = self.ask()
        self.assertEqual(reply.buttons[0][0][1], "bulk:yes")
        self.assistant.handle_button("bulk:no")
        self.assertEqual(len(self.store.pending_tasks()), 2)
        self.ask()
        self.assistant.handle_button("bulk:yes")
        self.assertEqual(self.store.pending_tasks(), [])

    def test_button_after_expiry(self):
        self.ask()
        self.moment += timedelta(minutes=6)
        self.assertIn("venció", self.assistant.handle_button("bulk:yes").text)
        self.assertEqual(len(self.store.pending_tasks()), 2)

    def test_bare_yes_without_request_goes_to_the_model(self):
        self.llm.next = intent("chat")
        self.assertEqual(self.assistant.handle_text("sí").text, "hola")
        self.assertEqual(len(self.store.pending_tasks()), 2)

    def test_listing_and_single_cancel_are_not_bulk(self):
        for text in ("qué pendientes tengo", "borra lo de limpiar"):
            self.llm.next = intent("list_tasks")
            self.assertNotIn("¿Cancelo", self.assistant.handle_text(text).text)

    def test_no_pending_tasks(self):
        self.ask()
        self.assistant.handle_text("sí")
        self.assertIn("No tienes", self.ask().text)

    def test_singular_wording(self):
        self.assistant.handle_text(f"/borrar {self.store.pending_tasks()[0].id}")
        self.assertIn("¿Cancelo esta tarea?", self.ask().text)


class SendTimeTests(Harness):
    def test_message_read_late_still_counts_from_send_time(self):
        self.llm.next = intent("create_task", title="A", relative_minutes=20)
        sent = self.moment - timedelta(hours=2)
        self.assistant.handle_text("x", sent)
        self.scheduler.tick()
        self.assertEqual(len(self.sent), 1)
        self.assertIn("Atrasado", self.sent[0])

    def test_time_valid_when_sent_is_not_rejected_when_read_late(self):
        self.llm.next = intent("create_task", title="A", date="2026-11-10", time="09:30")
        reply = self.assistant.handle_text("x", self.moment - timedelta(hours=2))
        self.assertNotIn("ya pasó", reply.text)
        self.assertIsNotNone(self.store.pending_tasks()[0].due_at)

    def test_future_send_time_is_clamped_to_now(self):
        self.llm.next = intent("create_task", title="A", relative_minutes=20)
        self.assistant.handle_text("x", self.moment + timedelta(days=1))
        self.assertEqual(self.store.pending_tasks()[0].due_at, int((self.moment + timedelta(minutes=20)).timestamp()))


class MemoryTests(Harness):
    def test_remember_and_list_and_forget(self):
        reply = self.say("mi contador es Luis", name="remember_fact", title="Mi contador es Luis")
        self.assertIn("Lo recordaré", reply.text)
        self.assertEqual(self.store.pending_tasks(), [])
        self.assertIn("Luis", self.assistant.handle_text("/memoria").text)
        fact_id = self.store.list_facts()[0][0]
        self.assistant.handle_text(f"/olvidar {fact_id}")
        self.assertEqual(self.store.list_facts(), [])
        self.assertEqual(self.store.search_facts("contador", 5), [])

    def test_forget_button(self):
        self.say("x", name="remember_fact", title="Dato")
        self.assistant.handle_button(f"forget:{self.store.list_facts()[0][0]}")
        self.assertEqual(self.store.list_facts(), [])

    def test_duplicate_fact_is_not_stored_twice(self):
        self.say("x", name="remember_fact", title="Mi gecko es Rocky")
        self.say("x", name="remember_fact", title="mi gecko es rocky")
        self.assertEqual(len(self.store.list_facts()), 1)

    def test_search_ignores_accents_and_stopwords(self):
        self.store.add_fact("El veterinario atendió a Rocky en León", 1)
        self.assertEqual(len(self.store.search_facts("cuándo atendio leon", 5)), 1)
        self.assertEqual(self.store.search_facts("qué es lo que", 5), [])

    def test_search_survives_fts_operators_in_user_text(self):
        for text in ('AND OR NOT "', "a* (b) NEAR", "col:valor -x ^y", "'; DROP TABLE facts; --"):
            self.store.search_facts(text, 5)
            self.store.search_messages(text, 5, 0)

    def test_chat_receives_relevant_memory(self):
        self.store.add_fact("Mi contador se llama Luis", 1)
        seen = []
        self.llm.reply = lambda text, history, memory: seen.append(memory) or "Luis"
        self.say("cómo se llama mi contador", name="chat")
        self.assertIn("Luis", seen[0])

    def test_chat_finds_older_conversation_but_not_recent_duplicates(self):
        self.say("x", name="chat")
        self.store.log_message("user", "compré un termostato nuevo", 100)
        for i in range(8):
            self.store.log_message("user", f"relleno {i}", 200 + i)
        found = self.store.search_messages("termostato", 3, 6)
        self.assertEqual([text for _, text in found], ["compré un termostato nuevo"])
        self.assertEqual(self.store.search_messages("relleno", 10, 6), [(200, "relleno 0"), (201, "relleno 1")])

    def test_commands_are_not_searchable(self):
        self.store.log_message("user", "/olvidar termostato", 1)
        for i in range(7):
            self.store.log_message("hermes", "x", 2 + i)
        self.assertEqual(self.store.search_messages("termostato", 3, 6), [])

    def test_existing_messages_are_indexed_on_upgrade(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "h.db"
            conn = sqlite3.connect(path)
            conn.executescript(
                "CREATE TABLE messages (id INTEGER PRIMARY KEY AUTOINCREMENT, ts INTEGER NOT NULL,"
                " role TEXT NOT NULL, text TEXT NOT NULL);"
                "INSERT INTO messages (ts, role, text) VALUES (1, 'user', 'mensaje antiguo');"
            )
            conn.close()
            store = Store(path)
            self.assertEqual(store.search_messages("antiguo", 3, 0), [(1, "mensaje antiguo")])
            store._conn.close()


class FakeClient:
    def __init__(self):
        self.sent = []
        self.updates = []
        self.downloads = 0

    def send_message(self, chat_id, text, buttons=None):
        self.sent.append((chat_id, text))

    def send_typing(self, _):
        pass

    def download_file(self, _, destination):
        self.downloads += 1
        destination.write_bytes(b"audio")

    def answer_button(self, _):
        pass

    def clear_buttons(self, *_):
        pass

    def get_updates(self, offset):
        return self.updates


class TelegramTests(Harness):
    def setUp(self):
        super().setUp()
        self.client = FakeClient()
        self.bot = TelegramBot(self.client, self.assistant, self.store, OWNER)
        self.llm.next = intent("create_task", title="A")

    @staticmethod
    def message(user, chat=None, chat_type="private", **extra):
        return {"message": {"from": {"id": user}, "chat": {"id": chat or user, "type": chat_type}, **extra}}

    def test_owner_creates_task(self):
        self.bot.handle_update(self.message(OWNER, text="hola"))
        self.assertEqual(len(self.store.pending_tasks()), 1)

    def test_stranger_is_ignored(self):
        self.bot.handle_update(self.message(999, text="hola"))
        self.assertEqual(self.client.sent, [])
        self.assertEqual(self.store.pending_tasks(), [])

    def test_group_is_ignored_even_for_owner(self):
        self.bot.handle_update(self.message(OWNER, chat=OWNER, chat_type="group", text="hola"))
        self.assertEqual(self.store.pending_tasks(), [])

    def test_stranger_button_is_ignored(self):
        self.say("x", title="A")
        task_id = self.store.pending_tasks()[0].id
        self.bot.handle_update({"callback_query": {
            "id": "1", "from": {"id": 999}, "data": f"done:{task_id}",
            "message": {"message_id": 1, "chat": {"id": 999, "type": "private"}},
        }})
        self.assertEqual(len(self.store.pending_tasks()), 1)

    def test_button_works_even_if_telegram_rejects_the_answer(self):
        from hermes.telegram import TelegramError

        def fail(*_):
            raise TelegramError("answerCallbackQuery: HTTP 400 (query is too old)")

        self.client.answer_button = fail
        self.client.clear_buttons = fail
        self.say("x", title="A")
        task_id = self.store.pending_tasks()[0].id
        with self.assertLogs("hermes.telegram", "WARNING"):
            self.bot.handle_update({"callback_query": {
                "id": "1", "from": {"id": OWNER}, "data": f"done:{task_id}",
                "message": {"message_id": 1, "chat": {"id": OWNER, "type": "private"}},
            }})
        self.assertEqual(self.store.pending_tasks(), [])
        self.assertEqual(len(self.client.sent), 1)

    def test_photo_goes_to_the_receipt_reader(self):
        import threading

        from hermes.assistant import Reply

        seen = []
        with tempfile.TemporaryDirectory() as tmp:
            bot = TelegramBot(self.client, self.assistant, self.store, OWNER, None, Path(tmp))
            bot.photo_handler = lambda image: (seen.append(image), Reply("🧾 Guardé: X"))[1]
            bot.handle_update(self.message(OWNER, photo=[{"file_id": "chica"}, {"file_id": "grande"}]))
            bot.handle_update(self.message(OWNER, document={"file_id": "doc", "mime_type": "image/jpeg"}))
            for thread in [t for t in threading.enumerate() if t.name == "recibo"]:
                thread.join(5)
            self.assertEqual(seen, [b"audio", b"audio"])  # El cliente falso descarga siempre lo mismo.
            self.assertEqual([text for _, text in self.client.sent].count("🧾 Guardé: X"), 2)
            self.assertEqual(list(Path(tmp).iterdir()), [])  # La copia temporal se borra.
        bot = TelegramBot(self.client, self.assistant, self.store, OWNER)
        bot.handle_update(self.message(OWNER, document={"file_id": "doc", "mime_type": "application/pdf"}))
        self.assertIn("fotos de recibos", self.client.sent[-1][1])

    def test_buttons_with_an_address_open_the_page(self):
        from hermes.telegram import TelegramClient

        client = TelegramClient("token-de-prueba")
        calls = []
        client.call = lambda method, payload, timeout=30.0: calls.append(payload)
        client.send_message(1, "hola", [[("✏️ Corregir", "https://baf.example.com/#apuntes/gastos"), ("🗑 No guardar", "rcpdel:3")]])
        self.assertEqual(calls[0]["reply_markup"]["inline_keyboard"], [[
            {"text": "✏️ Corregir", "url": "https://baf.example.com/#apuntes/gastos"},
            {"text": "🗑 No guardar", "callback_data": "rcpdel:3"},
        ]])

    def test_voice_without_transcriber_is_declined(self):
        self.bot.handle_update(self.message(OWNER, voice={"file_id": "a"}))
        self.assertIn("no están disponibles", self.client.sent[0][1])

    def voice_bot(self, tmp, transcriber):
        return TelegramBot(self.client, self.assistant, self.store, OWNER, transcriber, Path(tmp))

    def test_voice_note_becomes_a_task_and_audio_is_deleted(self):
        with tempfile.TemporaryDirectory() as tmp:
            bot = self.voice_bot(tmp, FakeTranscriber("pagar la luz"))
            bot.handle_update(self.message(OWNER, voice={"file_id": "a", "duration": 3}))
            self.assertEqual(os.listdir(tmp), [])
        self.assertEqual(self.store.pending_tasks()[0].title, "A")
        self.assertIn("Entendí: «pagar la luz»", self.client.sent[0][1])

    def test_failed_transcription_is_reported_and_cleans_up(self):
        with tempfile.TemporaryDirectory() as tmp:
            bot = self.voice_bot(tmp, FakeTranscriber(error=RuntimeError("roto")))
            with self.assertLogs("hermes.telegram", level="WARNING"):
                bot.handle_update(self.message(OWNER, voice={"file_id": "a", "duration": 3}))
            self.assertEqual(os.listdir(tmp), [])
        self.assertIn("No pude procesar", self.client.sent[0][1])
        self.assertEqual(self.store.pending_tasks(), [])

    def test_silent_audio_creates_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.voice_bot(tmp, FakeTranscriber("")).handle_update(
                self.message(OWNER, voice={"file_id": "a", "duration": 3})
            )
        self.assertEqual(self.store.pending_tasks(), [])

    def test_long_audio_is_rejected_before_download(self):
        transcriber = FakeTranscriber("x")
        with tempfile.TemporaryDirectory() as tmp:
            self.voice_bot(tmp, transcriber).handle_update(
                self.message(OWNER, voice={"file_id": "a", "duration": 900})
            )
        self.assertEqual(self.client.downloads, 0)

    def test_stranger_voice_is_not_downloaded(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.voice_bot(tmp, FakeTranscriber("x")).handle_update(
                self.message(999, voice={"file_id": "a", "duration": 3})
            )
        self.assertEqual(self.client.downloads, 0)
        self.assertEqual(self.store.pending_tasks(), [])

    def test_uses_real_send_time_of_message(self):
        self.llm.next = intent("create_task", title="A", relative_minutes=20)
        sent = self.moment - timedelta(hours=2)
        self.bot.handle_update(self.message(OWNER, text="en 20 minutos", date=int(sent.timestamp())))
        self.assertEqual(self.store.pending_tasks()[0].due_at, int((sent + timedelta(minutes=20)).timestamp()))

    def test_pairing_mode_only_reveals_chat_id(self):
        bot = TelegramBot(self.client, self.assistant, self.store, None)
        bot.handle_update(self.message(555, text="recuérdame algo"))
        self.assertEqual(self.client.sent, [(555, "Tu número de chat es: 555")])
        self.assertEqual(self.store.pending_tasks(), [])

    def test_offset_advances_even_if_handler_crashes(self):
        self.client.updates = [{"update_id": 7, **self.message(OWNER, text="hola")}]
        self.assistant.handle_text = lambda *_: 1 / 0
        with self.assertLogs("hermes.telegram", level="ERROR"):
            self.bot.poll_once()
        self.assertEqual(self.store.kv_get("telegram_offset"), "8")


if __name__ == "__main__":
    unittest.main()


class HookTests(Harness):
    """Ganchos genéricos del asistente (spec 003, T10). Sin ganchos todo responde como antes."""

    def test_answer_hook_runs_before_commands_and_hooks(self):
        calls = []
        self.assistant.text_hooks.append(lambda text, ref: calls.append("texto"))
        self.assistant.answer_hooks.append(lambda text, ref: Reply("era la respuesta"))
        reply = self.assistant.handle_text("/tareas")
        self.assertEqual(reply.text, "era la respuesta")
        self.assertEqual(calls, [])

    def test_answer_hook_string_is_prefixed_to_normal_reply(self):
        self.assistant.answer_hooks.append(lambda text, ref: "No cancelé nada.")
        reply = self.say("x", title="Pagar luz")
        self.assertTrue(reply.text.startswith("No cancelé nada."))
        self.assertIn("Pagar luz", reply.text)
        self.assertEqual(self.store.pending_tasks()[0].title, "Pagar luz")

    def test_answer_hook_none_changes_nothing(self):
        self.assistant.answer_hooks.append(lambda text, ref: None)
        reply = self.say("x", title="Pagar luz")
        self.assertTrue(reply.text.startswith("Listo, la anoté"))

    def test_create_hook_can_replace_creation(self):
        seen = []

        def hook(data, source, ref):
            seen.append((data["title"], source))
            return Reply("serie creada")

        self.assistant.create_hooks.append(hook)
        reply = self.say("cada martes pagar", title="Pagar")
        self.assertEqual(reply.text, "serie creada")
        self.assertEqual(seen, [("Pagar", "cada martes pagar")])
        self.assertEqual(self.store.pending_tasks(), [])

    def test_create_hook_none_creates_normally(self):
        self.assistant.create_hooks.append(lambda data, source, ref: None)
        self.say("x", title="Pagar")
        self.assertEqual(len(self.store.pending_tasks()), 1)

    def test_cancel_guard_stops_a_cancellation(self):
        self.say("x", title="Pagar")
        task = self.store.pending_tasks()[0]
        self.assistant.cancel_guards.append(lambda t: Reply("¿Solo esta vez?", awaits_answer=True))
        reply = self.assistant.handle_text(f"/borrar {task.id}")
        self.assertEqual(reply.text, "¿Solo esta vez?")
        self.assertTrue(reply.awaits_answer)
        self.assertEqual(self.store.get_task(task.id).status, "pending")

    def test_guarded_false_skips_the_guard(self):
        self.say("x", title="Pagar")
        task = self.store.pending_tasks()[0]
        self.assistant.cancel_guards.append(lambda t: Reply("¿Solo esta vez?"))
        self.assistant._finish(task.id, "cancelled", guarded=False)
        self.assertEqual(self.store.get_task(task.id).status, "cancelled")

    def test_cancel_guard_does_not_apply_to_done_or_steps(self):
        self.say("x", title="Mudanza", subtasks=["Empacar"])
        parent = next(t for t in self.store.pending_tasks() if t.title == "Mudanza")
        step = self.store.subtasks(parent.id)[0]
        self.assistant.cancel_guards.append(lambda t: Reply("pregunta"))
        self.assertNotEqual(self.assistant.handle_text(f"/borrar {step.id}").text, "pregunta")
        self.assertNotEqual(self.assistant.handle_text(f"/hecho {parent.id}").text, "pregunta")

    def test_finish_hook_on_done_with_pending_steps(self):
        closed = []
        self.assistant.finish_hooks.append(lambda t, status, now: closed.append((t.title, status)))
        self.say("x", title="Mudanza", subtasks=["Empacar"])
        parent = next(t for t in self.store.pending_tasks() if t.title == "Mudanza")
        self.assistant.handle_text(f"/hecho {parent.id}")
        self.assertEqual(closed, [("Mudanza", "done")])

    def test_finish_hook_on_last_step_completing_parent(self):
        closed = []
        self.assistant.finish_hooks.append(lambda t, status, now: closed.append((t.title, status)))
        self.say("x", title="Mudanza", subtasks=["Empacar"])
        parent = next(t for t in self.store.pending_tasks() if t.title == "Mudanza")
        step = self.store.subtasks(parent.id)[0]
        self.assistant.handle_text(f"/hecho {step.id}")
        self.assertEqual(closed, [("Mudanza", "done")])

    def test_finish_hook_not_called_for_a_step_alone(self):
        closed = []
        self.assistant.finish_hooks.append(lambda t, status, now: closed.append(t.title))
        self.say("x", title="Mudanza", subtasks=["Empacar", "Flete"])
        parent = next(t for t in self.store.pending_tasks() if t.title == "Mudanza")
        self.assistant.handle_text(f"/hecho {self.store.subtasks(parent.id)[0].id}")
        self.assertEqual(closed, [])

    def test_finish_hook_when_cancelling_all_pending_steps_is_not_called(self):
        closed = []
        self.assistant.finish_hooks.append(lambda t, status, now: closed.append(t.title))
        self.say("x", title="Mudanza", subtasks=["Empacar"])
        parent = next(t for t in self.store.pending_tasks() if t.title == "Mudanza")
        self.assistant.handle_text(f"/borrar {self.store.subtasks(parent.id)[0].id}")
        self.assertEqual(closed, [])

    def test_finish_hook_on_bulk_cancel(self):
        closed = []
        self.assistant.finish_hooks.append(lambda t, status, now: closed.append((t.title, status)))
        self.say("x", title="Pagar")
        self.assistant._request_bulk_cancel(self.moment)
        self.assistant.handle_button("bulk:yes")
        self.assertEqual(closed, [("Pagar", "cancelled")])

    def test_edit_hook_receives_changes_after_saving(self):
        seen = []

        def hook(task, changes):
            seen.append((self.store.get_task(task.id).title, dict(changes)))
            return Reply("¿Solo esta vez o también las próximas?", [[("Solo esta vez", "redit1:1")]], awaits_answer=True)

        self.assistant.edit_hooks.append(hook)
        self.say("x", title="Pagar")
        reply = self.say("cámbiala", name="edit_task", title="Pagar luz")
        self.assertEqual(seen, [("Pagar luz", {"title": "Pagar luz"})])
        self.assertIn("Corregida", reply.text)
        self.assertIn("¿Solo esta vez o también las próximas?", reply.text)
        self.assertTrue(reply.awaits_answer)
        self.assertIn(("Solo esta vez", "redit1:1"), reply.buttons[0])

    def test_task_mark_in_task_and_reminder_text(self):
        self.say("x", title="Pagar", date="2026-11-13", time="15:00")
        task = self.store.pending_tasks()[0]
        before = self.assistant.format_task(task)
        self.assistant.task_mark = lambda t: " · 🔁 cada 5 días"
        self.assertEqual(self.assistant.format_task(task), before + " · 🔁 cada 5 días")
        self.assertIn("urgencia media · 🔁 cada 5 días", self.assistant.reminder_text(task, self.moment))

    def test_channel_defaults_to_telegram_and_hook_sees_it(self):
        seen = []
        self.assistant.answer_hooks.append(lambda text, ref: seen.append(self.assistant.channel))
        self.assistant.handle_text("/ayuda")
        self.assistant.handle_text("/ayuda", channel="home")
        self.assistant.handle_text("/ayuda", spoken=True, channel="page")
        self.assertEqual(seen, ["telegram", "home", "page"])
        self.assertEqual(self.assistant.channel, "telegram")

    def test_reply_awaits_answer_defaults_to_false(self):
        self.assertFalse(Reply("x").awaits_answer)

    def test_all_day_task_shows_only_the_day(self):
        day = lambda d: int(datetime(2026, 11, d, 0, 0, tzinfo=TZ).timestamp())
        self.say("x", title="Pagar")
        task = self.store.pending_tasks()[0]
        for due, text in ((10, "Hoy"), (11, "Mañana"), (12, "jue 12 nov")):
            task = self.store.update_task(task.id, 0, due_at=day(due), all_day=1)
            self.assertEqual(self.assistant.format_when(task), text)
            self.assertNotIn(":", self.assistant.format_task(task))

    def test_normal_task_with_hour_is_unchanged(self):
        self.say("x", title="Pagar", date="2026-11-13", time="15:00")
        task = self.store.pending_tasks()[0]
        self.assertEqual(self.assistant.format_when(task), "viernes 13 nov, 15:00")
