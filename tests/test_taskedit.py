import http.client
import json
import re
import socket
import threading
import unittest
from datetime import date, datetime, time, timedelta, timezone

from hermes.assistant import Assistant, Reply
from hermes.config import DEFAULT_CATEGORIES, Config
from hermes.llm import LLMError
from hermes.recurrence import FormError
from hermes.recurring import Recurring
from hermes.status import VoiceStatus, start_status_server
from hermes.store import Store, scoped_category
from hermes.taskedit import EditError, TaskEditor

TZ = timezone(timedelta(hours=-6))
MOMENT = datetime(2026, 11, 10, 10, 0, tzinfo=TZ)
NOW = int(MOMENT.timestamp())


class EditorTests(unittest.TestCase):
    def setUp(self):
        config = Config(
            telegram_token="x", allowed_chat_id=1, ollama_url="", ollama_model="",
            db_path=":memory:", log_path="", summary_time=time(7, 30),
            default_task_time=time(9, 0), categories=DEFAULT_CATEGORIES,
        )
        self.store = Store(":memory:")
        self.editor = TaskEditor(Assistant(self.store, None, config, now=lambda: MOMENT))
        self.task = self.store.add_task("Pagar la luz", "finanzas", "media", NOW + 3600, "x", NOW)

    def apply(self, **payload):
        return self.editor.apply(payload)

    def test_edits_every_field(self):
        due = NOW + 86400
        self.store.update_task(self.task.id, NOW, notified_at=NOW)
        self.apply(action="edit", id=self.task.id, title="  Pagar   el agua ", category="casa",
                   urgency="alta", due_at=due, repeat_minutes=30)
        task = self.store.get_task(self.task.id)
        self.assertEqual((task.title, task.category, task.urgency, task.due_at, task.repeat_minutes),
                         ("Pagar el agua", "casa", "alta", due, 30))
        self.assertIsNone(task.notified_at)  # Fecha nueva: avisa otra vez.

    def test_same_date_keeps_notification(self):
        self.store.update_task(self.task.id, NOW, notified_at=NOW)
        self.apply(action="edit", id=self.task.id, due_at=self.task.due_at, urgency="baja")
        self.assertEqual(self.store.get_task(self.task.id).notified_at, NOW)

    def test_clear_date_and_repetition(self):
        self.store.update_task(self.task.id, NOW, repeat_minutes=60)
        self.apply(action="edit", id=self.task.id, due_at=None, repeat_minutes=None)
        task = self.store.get_task(self.task.id)
        self.assertEqual((task.due_at, task.repeat_minutes), (None, None))

    def test_repeating_without_date_starts_now(self):
        task = self.store.add_task("Tomar agua", "salud", "media", None, "x", NOW)
        self.apply(action="edit", id=task.id, repeat_minutes=60)
        self.assertEqual(self.store.get_task(task.id).due_at, NOW)

    def test_repeat_is_clamped(self):
        self.apply(action="edit", id=self.task.id, repeat_minutes=1)
        self.assertEqual(self.store.get_task(self.task.id).repeat_minutes, 5)

    def test_category_change_moves_pending_steps(self):
        step = self.store.add_task("Paso", "finanzas", "media", None, "x", NOW, parent_id=self.task.id)
        self.apply(action="edit", id=self.task.id, category="trabajo")
        self.assertEqual(self.store.get_task(step.id).category, "trabajo")

    def test_invalid_values_change_nothing(self):
        cases = [
            dict(title="   "), dict(title=5), dict(category="inventada"), dict(urgency="maxima"),
            dict(due_at="mañana"), dict(due_at=True), dict(due_at=10), dict(repeat_minutes=-3),
            dict(repeat_minutes="30"),
        ]
        for fields in cases:
            with self.assertRaises(EditError, msg=fields):
                self.apply(action="edit", id=self.task.id, **fields)
        task = self.store.get_task(self.task.id)
        self.assertEqual((task.title, task.category, task.urgency), ("Pagar la luz", "finanzas", "media"))

    def test_unknown_action_or_task(self):
        for payload in ({"action": "borrar_todo"}, {"action": "done", "id": 999}, {"action": "done", "id": "1"},
                        {"action": "done"}, [], "x"):
            with self.assertRaises(EditError, msg=payload):
                self.editor.apply(payload)

    def test_fields_outside_the_list_are_ignored(self):
        self.apply(action="edit", id=self.task.id, status="done", parent_id=7)
        task = self.store.get_task(self.task.id)
        self.assertEqual((task.status, task.parent_id), ("pending", None))

    def test_steps_done_and_parent_completes(self):
        self.apply(action="add_step", id=self.task.id, title="Buscar recibo")
        step = self.store.subtasks(self.task.id)[0]
        self.assertEqual(step.title, "Buscar recibo")
        message = self.apply(action="done", id=step.id)["message"]
        self.assertIn("terminaste", message)
        self.assertEqual(self.store.get_task(self.task.id).status, "done")

    def test_reopening_a_step_reopens_its_parent(self):
        self.apply(action="add_step", id=self.task.id, title="Paso")
        step = self.store.subtasks(self.task.id)[0]
        self.apply(action="done", id=step.id)
        self.apply(action="reopen", id=step.id)
        self.assertEqual(self.store.get_task(step.id).status, "pending")
        parent = self.store.get_task(self.task.id)
        self.assertEqual(parent.status, "pending")
        self.assertNotIn(self.task.id, [t["id"] for t in self.store.recently_finished(0)])

    def test_cancel_and_reopen(self):
        self.apply(action="cancel", id=self.task.id)
        self.assertEqual(self.store.get_task(self.task.id).status, "cancelled")
        with self.assertRaises(EditError):
            self.apply(action="edit", id=self.task.id, title="x")
        self.apply(action="reopen", id=self.task.id)
        self.assertEqual(self.store.get_task(self.task.id).status, "pending")
        with self.assertRaises(EditError):
            self.apply(action="reopen", id=self.task.id)

    def test_undoing_done_brings_back_the_steps_it_closed(self):
        self.apply(action="add_step", id=self.task.id, title="Buscar el recibo")
        self.apply(action="add_step", id=self.task.id, title="Ir al banco")
        self.apply(action="add_step", id=self.task.id, title="Guardar el comprobante")
        earlier, closing, untouched = self.store.subtasks(self.task.id)
        self.store.set_status(earlier.id, "done", NOW - 600)  # Ese paso ya estaba hecho de antes.
        self.apply(action="done", id=self.task.id)
        self.assertEqual({s.status for s in self.store.subtasks(self.task.id)}, {"done"})
        self.apply(action="reopen", id=self.task.id)
        self.assertEqual([(s.title, s.status) for s in self.store.subtasks(self.task.id)],
                         [("Buscar el recibo", "done"), ("Ir al banco", "pending"), ("Guardar el comprobante", "pending")])
        self.assertEqual(self.store.get_task(closing.id).completed_at, None)

    def test_undoing_cancel_brings_back_the_steps_too(self):
        self.apply(action="add_step", id=self.task.id, title="Paso")
        self.apply(action="cancel", id=self.task.id)
        self.apply(action="reopen", id=self.task.id)
        self.assertEqual([s.status for s in self.store.subtasks(self.task.id)], ["pending"])

    def test_add_step_needs_a_title(self):
        with self.assertRaises(EditError):
            self.apply(action="add_step", id=self.task.id, title=" ")
        self.assertEqual(self.store.subtasks(self.task.id), [])


class ScopeTests(unittest.TestCase):
    """Ámbito de tareas nuevas de store.py (spec 002, RF-6, RF-11, RF-15, RF-33)."""

    def setUp(self):
        self.store = Store(":memory:")

    def test_scoped_category_without_scope_keeps_proposal(self):
        self.assertEqual(scoped_category(None, None, [], "trabajo"), "trabajo")
        self.assertEqual(scoped_category(None, 5, [5], "trabajo"), "trabajo")

    def test_scoped_category_new_task(self):
        self.assertEqual(scoped_category("casa", None, [], "trabajo"), "casa")

    def test_scoped_category_step_of_new_task(self):
        self.assertEqual(scoped_category("casa", 7, [3, 7], "trabajo"), "casa")

    def test_scoped_category_step_of_existing_task(self):
        self.assertEqual(scoped_category("casa", 2, [7], "finanzas"), "finanzas")

    def test_new_tasks_forces_category_and_collects_ids(self):
        old = self.store.add_task("Vieja", "finanzas", "media", None, "x", NOW)
        with self.store.new_tasks("casa") as created:
            parent = self.store.add_task("Nueva", "trabajo", "media", None, "x", NOW)
            step = self.store.add_task("Paso", "trabajo", "media", None, "x", NOW, parent_id=parent.id)
            old_step = self.store.add_task("Paso viejo", "finanzas", "media", None, "x", NOW, parent_id=old.id)
        self.assertEqual(created, [parent.id, step.id, old_step.id])
        self.assertEqual(self.store.get_task(parent.id).category, "casa")
        self.assertEqual(self.store.get_task(step.id).category, "casa")
        self.assertEqual(self.store.get_task(old_step.id).category, "finanzas")
        self.assertEqual(self.store.get_task(old.id).category, "finanzas")

    def test_new_tasks_without_category_only_collects(self):
        with self.store.new_tasks() as created:
            task = self.store.add_task("Nueva", "trabajo", "media", None, "x", NOW)
        self.assertEqual(created, [task.id])
        self.assertEqual(self.store.get_task(task.id).category, "trabajo")

    def test_nothing_collected_outside_scope(self):
        with self.store.new_tasks("casa") as created:
            pass
        outside = self.store.add_task("Fuera", "trabajo", "media", None, "x", NOW)
        self.assertEqual(created, [])
        self.assertEqual(self.store.get_task(outside.id).category, "trabajo")

    def test_scope_is_reset_after_exit_even_on_error(self):
        with self.assertRaises(RuntimeError):
            with self.store.new_tasks("casa"):
                raise RuntimeError("fallo")
        task = self.store.add_task("Fuera", "trabajo", "media", None, "x", NOW)
        self.assertEqual(task.category, "trabajo")

    def test_two_threads_do_not_mix_scopes(self):
        a_in, b_done = threading.Event(), threading.Event()
        result: dict[str, object] = {}

        def scoped():
            with self.store.new_tasks("casa") as created:
                a_in.set()
                b_done.wait(5)  # El otro hilo crea su tarea con este ámbito abierto.
                task = self.store.add_task("Con ámbito", "trabajo", "media", None, "x", NOW)
            result["a"] = (task, created)

        def free():
            a_in.wait(5)
            result["b"] = self.store.add_task("Sin ámbito", "trabajo", "media", None, "x", NOW)
            b_done.set()

        threads = [threading.Thread(target=scoped), threading.Thread(target=free)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join(10)
        task_a, created = result["a"]
        self.assertEqual(self.store.get_task(task_a.id).category, "casa")
        self.assertEqual(created, [task_a.id])
        self.assertEqual(self.store.get_task(result["b"].id).category, "trabajo")

    def test_schema_does_not_change(self):
        before = [tuple(r) for r in self.store._conn.execute("SELECT type, name, sql FROM sqlite_master ORDER BY name")]
        with self.store.new_tasks("casa"):
            self.store.add_task("Nueva", "trabajo", "media", None, "x", NOW)
        after = [tuple(r) for r in self.store._conn.execute("SELECT type, name, sql FROM sqlite_master ORDER BY name")]
        self.assertEqual(before, after)


def interpretation(name, **fields):
    data = dict.fromkeys(("title", "date", "time", "relative_minutes", "category", "urgency", "task_id"))
    data.update(intent=name, **fields)
    return data


class SimulatedModel:
    """Modelo simulado: devuelve lo que se le indique y cuenta las llamadas. Sin red."""

    def __init__(self):
        self.next = None
        self.fail = False
        self.calls = 0
        self.during = None  # Algo que hacer dentro de la interpretación (por ejemplo, tocar la base).

    def interpret(self, *_):
        self.calls += 1
        if self.fail:
            raise LLMError("caído")
        if self.during:
            self.during()
        return self.next

    def reply(self, *_):
        return "hola"


class SayCategoryTests(unittest.TestCase):
    """«say» con «category» opcional (spec 002, RF-5, RF-6, RF-11, RF-32, RF-33, RF-35, RNF-5)."""

    def setUp(self):
        config = Config(
            telegram_token="x", allowed_chat_id=1, ollama_url="", ollama_model="",
            db_path=":memory:", log_path="", summary_time=time(7, 30),
            default_task_time=time(9, 0), categories=DEFAULT_CATEGORIES,
        )
        self.store = Store(":memory:")
        self.model = SimulatedModel()
        self.editor = TaskEditor(Assistant(self.store, self.model, config, now=lambda: MOMENT))
        self.old = self.store.add_task("Pagar la luz", "finanzas", "media", None, "x", NOW)

    def say(self, text, **extra):
        return self.editor.apply({"action": "say", "text": text, **extra})

    def categories(self):
        return {t.id: t.category for t in self.store.pending_tasks()}

    def test_new_task_and_steps_go_to_the_category(self):
        self.model.next = interpretation("create_task", title="Comprar tóner", category="trabajo",
                                         subtasks=["Pedir precio", "Pagar"])
        result = self.say("comprar tóner", category="casa")
        titles = {t.title: t for t in self.store.pending_tasks()}
        self.assertEqual([titles[n].category for n in ("Comprar tóner", "Pedir precio", "Pagar")], ["casa"] * 3)
        self.assertEqual(sorted(result["created"]),
                         sorted(titles[n].id for n in ("Comprar tóner", "Pedir precio", "Pagar")))
        self.assertTrue(result["ok"])

    def test_text_naming_another_category_stays_in_the_card_category(self):
        self.model.next = interpretation("create_task", title="Comprar tóner", category="trabajo")
        result = self.say("comprar tóner en trabajo", category="casa")
        self.assertEqual(self.store.get_task(result["created"][0]).category, "casa")

    def test_follow_up_goes_to_the_category(self):
        result = self.say("estoy esperando que Juan mande el contrato", category="casa")
        task = self.store.get_task(result["created"][0])
        self.assertEqual((task.kind, task.category), ("waiting", "casa"))
        self.assertEqual(self.model.calls, 0)

    def test_model_down_task_goes_to_the_category(self):
        self.model.fail = True
        result = self.say("llamar al plomero", category="casa")
        task = self.store.get_task(result["created"][0])
        self.assertEqual((task.title, task.category), ("llamar al plomero", "casa"))

    def test_steps_for_an_existing_task_keep_its_category_and_are_not_created(self):
        self.model.next = interpretation("add_subtasks", task_id=self.old.id, subtasks=["Ir al banco"])
        result = self.say("agrega ir al banco a pagar la luz", category="casa")
        self.assertEqual(sorted(self.categories().values()), ["finanzas", "finanzas"])
        self.assertEqual(result["created"], [])
        self.assertIn("Agregué", result["message"])

    def test_complete_and_edit_existing_leave_categories_alone(self):
        for name, fields in (("complete_task", {}), ("edit_task", {"urgency": "alta"})):
            task = self.store.add_task("Otra " + name, "finanzas", "media", None, "x", NOW)
            self.model.next = interpretation(name, task_id=task.id, **fields)
            with_category = self.say("hazlo", category="casa")
            self.assertEqual(with_category["created"], [])
            self.assertEqual(self.store.get_task(task.id).category, "finanzas")
            if name == "edit_task":
                other = self.store.add_task("Otra más", "finanzas", "media", None, "x", NOW)
                self.model.next = interpretation(name, task_id=other.id, **fields)
                self.assertEqual(self.say("hazlo")["message"].split(":")[0],
                                 with_category["message"].split(":")[0])
        self.assertEqual(self.categories()[self.old.id], "finanzas")

    def test_fact_and_question_create_nothing(self):
        self.model.next = interpretation("remember_fact", title="La clave está en el cajón")
        fact = self.say("recuerda que la clave está en el cajón", category="casa")
        self.model.next = interpretation("chat")
        question = self.say("¿cómo estás?", category="casa")
        self.assertEqual((fact["created"], question["created"]), ([], []))
        self.assertEqual(question["message"], "hola")
        self.assertEqual(self.categories(), {self.old.id: "finanzas"})

    def test_create_and_something_else_in_the_same_send(self):
        def also_add_a_step_to_the_old_task():
            self.store.add_task("Paso suelto", "finanzas", "media", None, "x", NOW, parent_id=self.old.id)

        self.model.during = also_add_a_step_to_the_old_task
        self.model.next = interpretation("create_task", title="Nueva", category="trabajo")
        result = self.say("nueva", category="casa")
        by_title = {t.title: t for t in self.store.pending_tasks()}
        self.assertEqual(by_title["Nueva"].category, "casa")
        self.assertEqual(by_title["Paso suelto"].category, "finanzas")
        self.assertEqual(result["created"], [by_title["Nueva"].id])

    def test_invalid_category_fails_before_the_model_and_creates_nothing(self):
        self.model.next = interpretation("create_task", title="Nada")
        for value, shown in (("reptilesx", "reptilesx"), ("Cocina", "Cocina")):
            with self.assertRaises(EditError) as raised:
                self.say("algo", category=value)
            self.assertEqual(str(raised.exception), f"La categoría {shown} ya no existe; usa la caja de arriba.")
        for value in ("", "  ", "\t", None):
            with self.assertRaises(EditError) as raised:
                self.say("algo", category=value)
            self.assertEqual(str(raised.exception), "Esa categoría ya no existe; usa la caja de arriba.")
        self.assertEqual(self.model.calls, 0)
        self.assertEqual(self.categories(), {self.old.id: "finanzas"})

    def test_top_box_keeps_the_model_category_and_returns_created(self):
        self.model.next = interpretation("create_task", title="Comprar tóner", category="trabajo")
        result = self.say("comprar tóner")
        self.assertEqual([result["created"], self.store.get_task(result["created"][0]).category],
                         [result["created"], "trabajo"])
        self.assertEqual(len(result["created"]), 1)

    def test_answer_from_the_top_box_does_not_inherit_the_card_category(self):
        self.model.next = interpretation("create_task", title="Comprar tóner", category="trabajo")
        first = self.say("comprar tóner", category="casa")
        self.assertEqual(self.store.get_task(first["created"][0]).category, "casa")
        self.model.next = interpretation("create_task", title="Otra", category="salud")
        second = self.say("otra")
        self.assertEqual(self.store.get_task(second["created"][0]).category, "salud")
        # «Mejor ponla en trabajo» edita la tarea creada desde la tarjeta.
        self.model.next = interpretation("edit_task", task_id=first["created"][0], category="trabajo")
        edited = self.say("mejor ponla en trabajo")
        self.assertEqual(edited["created"], [])
        self.assertEqual(self.store.get_task(first["created"][0]).category, "trabajo")

    def test_scope_does_not_leak_after_a_failed_send(self):
        self.model.fail = False
        self.model.next = interpretation("bogus")  # Intención desconocida: no rompe el ámbito.
        try:
            self.say("x", category="casa")
        except Exception:
            pass
        task = self.store.add_task("Suelta", "trabajo", "media", None, "x", NOW)
        self.assertEqual(task.category, "trabajo")


class SayOverHttpTests(unittest.TestCase):
    """Por HTTP, con Origin y token (RNF-2)."""

    def setUp(self):
        config = Config(
            telegram_token="x", allowed_chat_id=1, ollama_url="", ollama_model="",
            db_path=":memory:", log_path="", summary_time=time(7, 30),
            default_task_time=time(9, 0), categories=DEFAULT_CATEGORIES,
        )
        self.store = Store(":memory:")
        self.model = SimulatedModel()
        self.model.next = interpretation("create_task", title="Comprar tóner", category="trabajo")
        editor = TaskEditor(Assistant(self.store, self.model, config, now=lambda: MOMENT))
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.status = VoiceStatus()
        self.status.set_action("tasks", editor.apply)
        self.server = start_status_server(self.status, self.port)
        page = self.request("GET", "/")[1].decode("utf-8")
        self.token = re.search(r'name="hermes-token" content="([^"]+)"', page).group(1)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def request(self, method, path, body=None, **headers):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request(method, path, body=body, headers={"Host": f"127.0.0.1:{self.port}", **headers})
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response, data

    def post(self, payload, **overrides):
        headers = {"Origin": f"http://127.0.0.1:{self.port}", "X-Hermes-Token": self.token,
                   "Content-Type": "application/json", **overrides}
        return self.request("POST", "/tasks", json.dumps(payload), **headers)

    def test_say_with_category_over_http(self):
        response, body = self.post({"action": "say", "text": "comprar tóner", "category": "casa"})
        self.assertEqual(response.status, 200)
        created = json.loads(body)["created"]
        self.assertEqual([self.store.get_task(i).category for i in created], ["casa"])

    def test_say_without_token_is_forbidden(self):
        response, _ = self.post({"action": "say", "text": "comprar tóner", "category": "casa"},
                                **{"X-Hermes-Token": "x"})
        self.assertEqual(response.status, 403)
        self.assertEqual(self.store.pending_tasks(), [])

    def test_unknown_category_over_http_is_a_400_with_the_message(self):
        response, body = self.post({"action": "say", "text": "algo", "category": "cocina"})
        self.assertEqual(response.status, 400)
        self.assertEqual(json.loads(body)["error"], "La categoría cocina ya no existe; usa la caja de arriba.")
        self.assertEqual(self.model.calls, 0)


class RecurringEditTests(unittest.TestCase):
    """Spec 003, T15: copias de series en la página (RF-14, RF-29, RF-33, RF-38, RF-40, RF-59, RF-65, RF-67)."""

    def setUp(self):
        self.config = Config(
            telegram_token="x", allowed_chat_id=1, ollama_url="", ollama_model="",
            db_path=":memory:", log_path="", summary_time=time(7, 30),
            default_task_time=time(9, 0), categories=DEFAULT_CATEGORIES,
        )
        self.store = Store(":memory:")
        self.model = SimulatedModel()
        self.assistant = Assistant(self.store, self.model, self.config, now=lambda: MOMENT)
        self.recurring = Recurring(self.store, self.assistant, self.config, lambda: MOMENT, Reply)
        self.assistant.cancel_guards.append(self.recurring.cancel_guard)
        self.assistant.edit_hooks.append(self.recurring.edit_hook)
        self.assistant.answer_hooks.append(self.recurring.answer_hook)
        self.assistant.finish_hooks.append(self.recurring.on_closed)
        self.editor = TaskEditor(self.assistant)
        self.editor.recurring = self.recurring
        self.editor.reopen_hooks.append(self.recurring.on_reopened)
        self.series = self.store.add_series(
            NOW, title="Regar", category="casa", urgency="media", steps=["Llenar"], kind="days", every=5,
            weekdays=None, month_day=None, mode="completion", remind_at=None, deadline_days=None,
            repeat_minutes=None, anchor="2026-11-10", next_on=None, paused=0,
        )
        self.copy = self.recurring.appear(self.store.get_series(self.series["id"]), date(2026, 11, 10), False)

    def apply(self, **payload):
        return self.editor.apply(payload)

    def series_now(self):
        return self.store.get_series(self.series["id"])

    def test_say_reports_a_question_without_buttons_in_the_page_channel(self):
        self.model.next = interpretation("cancel_task", task_id=self.copy.id)
        result = self.apply(action="say", text="cancela regar")
        self.assertEqual((result["message"], result["awaits"]), ("¿Solo esta vez o para siempre?", True))
        self.assertEqual(json.loads(self.store.kv_get("recurring_question"))["channel"], "page")
        self.assertEqual(self.store.get_task(self.copy.id).status, "pending")

    def test_say_without_question_does_not_await(self):
        self.model.next = interpretation("create_task", title="Comprar tóner", category="casa")
        self.assertFalse(self.apply(action="say", text="comprar tóner")["awaits"])

    def test_the_answer_from_the_page_is_attended_in_the_page_channel(self):
        self.model.next = interpretation("cancel_task", task_id=self.copy.id)
        self.apply(action="say", text="cancela regar")
        result = self.apply(action="say", text="solo esta vez")
        self.assertIn("Cancelada solo esta vez", result["message"])
        self.assertEqual(self.store.get_task(self.copy.id).status, "cancelled")

    def test_edit_forward_saves_in_the_copy_and_the_template(self):
        self.apply(action="edit", id=self.copy.id, urgency="alta", title="Regar el patio", scope="forward")
        task = self.store.get_task(self.copy.id)
        self.assertEqual((task.urgency, task.title), ("alta", "Regar el patio"))
        series = self.series_now()
        self.assertEqual((series["urgency"], series["title"]), ("alta", "Regar el patio"))

    def test_edit_once_saves_only_the_copy(self):
        self.apply(action="edit", id=self.copy.id, urgency="alta", scope="once")
        self.assertEqual(self.store.get_task(self.copy.id).urgency, "alta")
        self.assertEqual(self.series_now()["urgency"], "media")

    def test_edit_without_scope_on_a_live_copy_saves_nothing(self):
        with self.assertRaises(EditError):
            self.apply(action="edit", id=self.copy.id, urgency="alta")
        self.assertEqual(self.store.get_task(self.copy.id).urgency, "media")

    def test_edit_with_scope_on_a_copy_that_changed_is_rejected(self):
        self.store.delete_series(self.series["id"])
        for scope in ("once", "forward"):
            with self.assertRaises(EditError) as raised:
                self.apply(action="edit", id=self.copy.id, urgency="alta", scope=scope)
            self.assertEqual(str(raised.exception), "Esa tarea ya cambió. Recarga la página.")
        self.assertEqual(self.store.get_task(self.copy.id).urgency, "media")

    def test_invalid_scope_is_rejected(self):
        with self.assertRaises(EditError):
            self.apply(action="edit", id=self.copy.id, urgency="alta", scope="siempre")

    def test_dates_and_deadline_do_not_ask_for_scope(self):
        due = NOW + 3 * 86400
        self.apply(action="edit", id=self.copy.id, due_at=due, deadline_at=due + 3600)
        task = self.store.get_task(self.copy.id)
        self.assertEqual((task.due_at, task.deadline_at), (due, due + 3600))

    def test_step_and_normal_task_edits_do_not_ask(self):
        step = self.store.subtasks(self.copy.id, "pending")[0]
        self.apply(action="edit", id=step.id, title="Llenar el balde")
        normal = self.store.add_task("Suelta", "casa", "media", None, "x", NOW)
        self.apply(action="edit", id=normal.id, urgency="alta")
        self.assertEqual(self.store.get_task(normal.id).urgency, "alta")

    def test_switch_off_does_not_ask(self):
        object.__setattr__(self.config, "recurring_enabled", False)
        self.apply(action="edit", id=self.copy.id, urgency="alta")
        self.assertEqual(self.store.get_task(self.copy.id).urgency, "alta")

    def test_due_day_keeps_all_day(self):
        self.assertEqual(self.store.get_task(self.copy.id).all_day, 1)
        self.apply(action="edit", id=self.copy.id, due_day="2026-11-12")
        task = self.store.get_task(self.copy.id)
        self.assertEqual((task.all_day, task.due_at), (1, int(datetime(2026, 11, 12, tzinfo=TZ).timestamp())))

    def test_due_day_must_be_a_date_of_an_all_day_task(self):
        for bad in ("12/11", 5, "2026-13-40", ""):
            with self.assertRaises(EditError, msg=bad):
                self.apply(action="edit", id=self.copy.id, due_day=bad)
        normal = self.store.add_task("Suelta", "casa", "media", NOW, "x", NOW)
        with self.assertRaises(EditError):
            self.apply(action="edit", id=normal.id, due_day="2026-11-12")
        self.assertEqual(self.store.get_task(self.copy.id).all_day, 1)

    def test_delete_of_an_active_copy_is_rejected_and_a_normal_task_is_deleted(self):
        with self.assertRaises(EditError) as raised:
            self.apply(action="delete", id=self.copy.id)
        self.assertEqual(str(raised.exception), "Esa tarea ya cambió. Recarga la página.")
        self.assertIsNone(self.store.get_task(self.copy.id).deleted_at)
        normal = self.store.add_task("Suelta", "casa", "media", None, "x", NOW)
        self.apply(action="delete", id=normal.id)
        self.assertIsNotNone(self.store.get_task(normal.id).deleted_at)

    def test_delete_of_a_closed_copy_is_allowed(self):
        self.assistant._finish(self.copy.id, "done")
        self.apply(action="delete", id=self.copy.id)
        self.assertIsNotNone(self.store.get_task(self.copy.id).deleted_at)

    def test_reopen_calls_the_hooks_for_the_copy_and_for_its_step(self):
        seen = []
        self.editor.reopen_hooks.append(lambda task: seen.append(task.id))
        self.assistant._finish(self.copy.id, "done")
        self.apply(action="reopen", id=self.copy.id)
        self.assertEqual(seen, [self.copy.id])
        self.assertEqual(self.store.get_task(self.copy.id).status, "pending")
        step = self.store.subtasks(self.copy.id)[0]
        self.assistant._finish(step.id, "done")  # Su único paso: la copia se completa sola.
        self.assertEqual(self.store.get_task(self.copy.id).status, "done")
        seen.clear()
        self.apply(action="reopen", id=step.id)
        self.assertEqual(seen, [self.copy.id])

    def test_reopen_of_a_normal_task_works_without_hooks(self):
        normal = self.store.add_task("Suelta", "casa", "media", None, "x", NOW)
        self.assistant._finish(normal.id, "done")
        self.apply(action="reopen", id=normal.id)
        self.assertEqual(self.store.get_task(normal.id).status, "pending")

    def test_series_actions_go_to_recurring(self):
        form = {"title": "Revisar el filtro", "category": "casa", "urgency": "alta", "steps": [], "kind": "days",
                "every": 3, "mode": "completion", "remind_at": "", "deadline_days": "", "repeat_minutes": ""}
        result = self.apply(action="series_create", **form)
        self.assertTrue(result["ok"])
        self.assertIn("Revisar el filtro", result["message"])
        self.apply(action="series_pause", id=self.series["id"])
        self.assertEqual(self.series_now()["paused"], 1)
        self.apply(action="series_resume", id=self.series["id"])
        self.assertEqual(self.series_now()["paused"], 0)
        self.apply(action="copy_cancel", id=self.copy.id, scope="once")
        self.assertEqual(self.store.get_task(self.copy.id).status, "cancelled")
        self.apply(action="series_delete", id=self.series["id"])
        self.assertIsNone(self.series_now())
        self.assertEqual(self.apply(action="question_expired"), {"ok": True, "message": ""})

    def test_form_error_keeps_its_field(self):
        with self.assertRaises(FormError) as raised:
            self.apply(action="series_create", title="", kind="days", every=1)
        self.assertEqual(raised.exception.field, "title")

    def test_copy_cancel_of_a_copy_that_changed_is_a_value_error(self):
        self.assistant._finish(self.copy.id, "done")
        with self.assertRaises(ValueError) as raised:
            self.apply(action="copy_cancel", id=self.copy.id, scope="once")
        self.assertEqual(str(raised.exception), "Esa tarea ya cambió. Recarga la página.")

    def test_series_actions_without_recurring_are_rejected(self):
        bare = TaskEditor(self.assistant)
        with self.assertRaises(EditError):
            bare.apply({"action": "series_pause", "id": 1})


class EndpointTests(unittest.TestCase):
    def setUp(self):
        with socket.socket() as probe:
            probe.bind(("127.0.0.1", 0))
            self.port = probe.getsockname()[1]
        self.calls = []
        self.status = VoiceStatus()
        self.status.set_action("tasks", self.fake_action)
        self.server = start_status_server(self.status, self.port)
        page = self.request("GET", "/")[1].decode("utf-8")
        self.token = re.search(r'name="hermes-token" content="([^"]+)"', page).group(1)

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()

    def fake_action(self, payload):
        self.calls.append(payload)
        if payload.get("action") == "mal":
            raise EditError("Dato inválido.")
        if payload.get("action") == "formulario":
            raise FormError("every", "Elige de 1 a 365.")
        if payload.get("action") == "roto":
            raise RuntimeError("interno")
        return {"ok": True, "message": "Listo"}

    def request(self, method, path, body=None, **headers):
        connection = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        connection.request(method, path, body=body, headers={"Host": f"127.0.0.1:{self.port}", **headers})
        response = connection.getresponse()
        data = response.read()
        connection.close()
        return response, data

    def post(self, payload, **overrides):
        headers = {"Origin": f"http://127.0.0.1:{self.port}", "X-Hermes-Token": self.token,
                   "Content-Type": "application/json", **overrides}
        return self.request("POST", "/tasks", json.dumps(payload), **headers)

    def test_valid_request(self):
        response, body = self.post({"action": "done", "id": 3})
        self.assertEqual(response.status, 200)
        self.assertEqual(json.loads(body)["message"], "Listo")
        self.assertEqual(self.calls, [{"action": "done", "id": 3}])

    def test_validation_errors_are_shown(self):
        response, body = self.post({"action": "mal"})
        self.assertEqual(response.status, 400)
        self.assertEqual(json.loads(body)["error"], "Dato inválido.")

    def test_form_errors_carry_their_field(self):
        response, body = self.post({"action": "formulario"})
        self.assertEqual(response.status, 400)
        self.assertEqual(json.loads(body), {"error": "Elige de 1 a 365.", "field": "every"})
        response, body = self.post({"action": "mal"})
        self.assertNotIn("field", json.loads(body))

    def test_new_actions_without_token_are_forbidden(self):
        for action in ("series_create", "series_update", "series_pause", "series_resume", "series_delete",
                       "copy_cancel", "question_expired"):
            self.assertEqual(self.post({"action": action, "id": 1}, **{"X-Hermes-Token": "x"})[0].status, 403, action)
        self.assertEqual(self.calls, [])

    def test_internal_errors_are_hidden(self):
        with self.assertLogs("hermes.status", level="ERROR"):
            response, body = self.post({"action": "roto"})
        self.assertEqual(response.status, 500)
        self.assertNotIn("interno", body.decode("utf-8"))

    def test_other_websites_are_rejected(self):
        for overrides in ({"Origin": "https://malicioso.example"}, {"X-Hermes-Token": "x"},
                          {"X-Hermes-Token": "ñ" * 5}, {"Host": "malicioso.example"}):
            self.assertEqual(self.post({"action": "done", "id": 1}, **overrides)[0].status, 403, overrides)
        self.assertEqual(self.calls, [])

    def test_form_posts_are_rejected(self):
        self.assertEqual(self.post({"action": "done", "id": 1}, **{"Content-Type": "text/plain"})[0].status, 400)
        self.assertEqual(self.calls, [])

    def test_without_editor_the_path_does_not_exist(self):
        bare = VoiceStatus()
        self.assertFalse(bare.has_action("tasks"))


if __name__ == "__main__":
    unittest.main()
