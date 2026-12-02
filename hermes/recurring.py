"""Tareas recurrentes: la E/S que une la lógica pura de `recurrence.py` con la base y el asistente.

Una serie vive en la tabla `series` (con su plantilla) y cada copia es una tarea normal vinculada con
`series_id`. Aquí se crea la serie desde una frase, aparecen las copias, se cuenta cuando se cierran o
se reabren y se marcan con 🔁. No abre la base por su cuenta: todo pasa por `Store`.
"""
from __future__ import annotations

import json
import logging
import re
from dataclasses import replace
from datetime import date, datetime, time
from typing import Any, Callable

from . import recurrence
from .assistant import Reply, buttons_for, clean_repeat, clean_subtasks, repeat_in_text
from .recurrence import AskDays, FormError, Parsed, Rule, RuleProblem
from .scheduler import summary_hour
from .store import Store, Task

log = logging.getLogger(__name__)

QUESTION_KEY = "recurring_question"  # La pregunta sin botones pendiente (un JSON; una sola a la vez).
QUESTION_SECONDS = 120  # Plazo para contestar una pregunta sin botones (RF-65).
ENABLED_SEEN_KEY = "recurring_enabled_seen"  # «1» o «0»: cómo vio el interruptor la última revisión (RF-45).
MORNING_KEY = "recurring_morning_date"  # Día en que se mandó (o no hacía falta) el mensaje de RF-55.
EDIT_KEY = "recurring_edit:"  # + id de la copia: el cambio que espera «Solo esta vez / También las próximas» (Telegram).
FORWARD_FIELDS = ("title", "category", "urgency", "repeat_minutes")  # Lo que «También las próximas» copia a la plantilla.
KEPT_IN_COPY = "El cambio quedó solo en esta tarea."
LAST_SORT = "9999-12-31"  # next_sort de lo pausado o sin próxima fecha: va al final.
APPEARED_KEY = "recurring_appeared:"  # + id de la serie: cuándo apareció su última copia.

_HOUR = re.compile(r"\s*(\d{1,2}):(\d{2})\s*")


def rule_of(series: dict[str, Any]) -> Rule:
    """La regla de periodicidad de una serie guardada."""
    weekdays = tuple(int(day) for day in str(series["weekdays"]).split(",")) if series.get("weekdays") else ()
    return Rule(
        series["kind"], series["every"], weekdays, series.get("month_day"), series["mode"],
        date.fromisoformat(series["anchor"]),
    )


def _hhmm(value: Any) -> time | None:
    """La hora de aviso «HH:MM» de la plantilla, o None si no hay o no es válida."""
    match = _HOUR.fullmatch(value) if isinstance(value, str) else None
    if not match or int(match.group(1)) > 23 or int(match.group(2)) > 59:
        return None
    return time(int(match.group(1)), int(match.group(2)))


def _cut(text: str, span: tuple[int, int]) -> str:
    return re.sub(r"\s+", " ", text[: span[0]] + " " + text[span[1]:]).strip(" ,.;:-")


class Recurring:
    """Series de tareas recurrentes: crear, hacer aparecer copias, cerrarlas, reabrirlas y marcarlas."""

    def __init__(
        self, store: Store, assistant: Any, config: Any, now: Callable[[], datetime], reply: type = Reply
    ) -> None:
        self.store = store
        self.assistant = assistant
        self.config = config
        self._now = now
        self.reply = reply
        self.scheduler: Any = None  # Lo pone `connect`: de ahí salen `send` e `in_quiet_hours`.

    @property
    def enabled(self) -> bool:
        return bool(self.config.recurring_enabled)

    def _stamp(self) -> int:
        return int(self._now().timestamp())

    # --- Copias ---

    def active_copy(self, series_id: int) -> Task | None:
        """La copia pendiente de una serie (la principal, no sus pasos), si la hay (RF-26)."""
        for task in self.store.pending_tasks():
            if task.series_id == series_id and task.parent_id is None and task.deleted_at is None:
                return task
        return None

    def appear(self, series: dict[str, Any], day: date, by_user: bool) -> Task | None:
        """Crea la copia de la serie con la fecha `day`; None si ya hay una activa (RF-18, RF-26, RF-71).

        Sin mensaje aparte (RF-30, RF-57): el aviso de su hora lo manda el scheduler. Si la copia nace por
        una acción del usuario con su hora de aviso ya pasada, se deja como avisada para que no suene un ⏰
        «atrasado» justo después de la respuesta (RF-71).
        """
        now = self._now()
        now_ts = int(now.timestamp())
        due_at, all_day, deadline_at = recurrence.instants(
            day, _hhmm(series.get("remind_at")), series.get("deadline_days"), now.tzinfo
        )
        with self.store._lock:  # La comprobación y la inserción van juntas: nunca dos copias activas.
            if self.active_copy(series["id"]) is not None:
                return None
            copy = self.store.add_task(
                series["title"], series["category"], series["urgency"], due_at, "recurrente", now_ts,
                series.get("repeat_minutes"), deadline_at=deadline_at,
            )
            changes: dict[str, Any] = {"series_id": series["id"], "all_day": int(all_day)}
            if by_user and not all_day and due_at <= now_ts:
                changes["notified_at"] = now_ts
            copy = self.store.update_task(copy.id, now_ts, **changes)  # type: ignore[assignment]
            for step in series.get("steps") or []:
                self.store.add_task(step, copy.category, "media", None, "recurrente", now_ts, parent_id=copy.id)
            self.store.update_series(
                series["id"], now_ts, last_copy_id=copy.id, last_copy_on=day.isoformat(), next_on=None
            )
            self.store.kv_set(f"{APPEARED_KEY}{series['id']}", str(now_ts))  # Cuándo apareció, para Insistir (RF-32).
        return copy

    # --- Aparición programada y mensajes (RF-20, RF-21, RF-27, RF-45, RF-55, RF-56, RF-62, RF-68) ---

    def connect(self, scheduler: Any) -> None:
        """Engancha la aparición (sin mensajes, también con «No me molestes») y los mensajes al scheduler."""
        self.scheduler = scheduler
        scheduler.always_ticks.append(self.appear_tick)
        scheduler.extra_ticks.append(self.message_tick)

    def appear_tick(self, now: datetime) -> None:
        """Hace aparecer las copias que tocan; sin ningún mensaje (RF-30). Con el interruptor apagado, nada."""
        today = now.date()
        enabled = self.enabled
        if enabled and self.store.kv_get(ENABLED_SEEN_KEY) == "0":
            for series in self.store.series_list():  # Se volvió a encender: la siguiente se recalcula (RF-45).
                if not series["paused"]:
                    next_on = date.fromisoformat(series["next_on"]) if series["next_on"] else None
                    resumed = recurrence.on_resume(
                        rule_of(series), next_on, today, self.active_copy(series["id"]) is not None
                    )
                    self.store.update_series(
                        series["id"], int(now.timestamp()), next_on=resumed.isoformat() if resumed else None
                    )
        seen = "1" if enabled else "0"
        if self.store.kv_get(ENABLED_SEEN_KEY) != seen:
            self.store.kv_set(ENABLED_SEEN_KEY, seen)
        for series in self.store.series_list():
            next_on = date.fromisoformat(series["next_on"]) if series["next_on"] else None
            day = recurrence.pending_appearance(
                rule_of(series), next_on, today, self.active_copy(series["id"]) is not None,
                bool(series["paused"]), enabled,
            )
            if day is not None:
                self.appear(series, day, by_user=False)

    def _copies_of_today(self, now: datetime) -> list[Task]:
        """Las copias activas con solo el día (sin hora de aviso) y fecha de hoy."""
        return [
            task for task in self.store.pending_tasks()
            if task.series_id is not None and task.parent_id is None and task.deleted_at is None
            and task.all_day and task.due_at is not None
            and datetime.fromtimestamp(task.due_at, now.tzinfo).date() == now.date()
        ]

    def message_tick(self, now: datetime) -> None:
        """El mensaje de las copias del día con el resumen apagado (RF-55) e Insistir de las copias sin hora (RF-32)."""
        at = summary_hour(self.config, self.store)
        today = now.date().isoformat()
        # RF-50: el mensaje de RF-55 se calla con el interruptor apagado; Insistir (RF-32) sigue como en cualquier tarea.
        if (
            self.enabled and not self.config.summary_enabled
            and now.time() >= at and self.store.kv_get(MORNING_KEY) != today
        ):
            copies = self._copies_of_today(now)
            if copies:
                text = "🔁 Hoy te tocan:\n" + "\n".join(f"• {task.title}{self.task_mark(task)}" for task in copies)
                try:
                    self.scheduler.send(text, [])
                except Exception as exc:
                    log.warning("No se pudo enviar las recurrentes de hoy: %s", exc)
                    return
            self.store.kv_set(MORNING_KEY, today)  # Un solo mensaje al día, haya o no copias.
        if self.scheduler.in_quiet_hours(now):
            return
        for task in self.store.pending_tasks():
            if (
                task.series_id is None or task.parent_id is not None or task.deleted_at is not None
                or not task.all_day or not task.repeat_minutes or task.notified_at is not None
                or task.due_at is None
            ):
                continue
            day = datetime.fromtimestamp(task.due_at, now.tzinfo).date()
            appeared = datetime.fromtimestamp(int(self.store.kv_get(f"{APPEARED_KEY}{task.series_id}") or 0), now.tzinfo)
            if now < recurrence.insist_start(day, at, appeared, now.tzinfo):
                continue
            try:
                self.scheduler.send(self.assistant.reminder_text(task, now, repeated=True), buttons_for(task))
            except Exception as exc:
                log.warning("No se pudo insistir con la recurrente %s: %s", task.id, exc)
                return
            self.store.update_task(task.id, int(now.timestamp()), notified_at=int(now.timestamp()))

    # --- Crear desde una frase (RF-8 a RF-17, RF-64) ---

    def create_hook(self, data: dict[str, Any], source: str, reference: datetime) -> Reply | None:
        """Gancho de `Assistant._create`: si la frase trae una periodicidad de días o más, crea la serie."""
        if not self.enabled:
            return None  # RF-50: sigue como una tarea normal.
        found = recurrence.parse(source)
        if found is None:
            return None  # Solo minutos u horas (o nada): Insistir sobre una tarea normal (RF-12).
        if isinstance(found, RuleProblem):
            return self.reply(found.text)
        if isinstance(found, AskDays):
            return self.ask_days(data, source)
        return self.create_from_phrase(data, source, found)

    def ask_days(self, data: dict[str, Any], source: str) -> Reply:
        """«Dos veces por semana» sin días: se guarda el borrador y se pregunta cuáles (RF-64)."""
        self.store.kv_set(
            QUESTION_KEY,
            json.dumps(
                {
                    "channel": self.assistant.channel,
                    "kind": "days",
                    "draft": {"data": data, "source": source},
                    "expires": self._stamp() + QUESTION_SECONDS,
                },
                ensure_ascii=False,
            ),
        )
        return self.reply("¿Qué días de la semana? Por ejemplo: «martes y viernes».", awaits_answer=True)

    def _title(self, data: dict[str, Any], source: str, parsed: Parsed) -> str:
        """El título sin la periodicidad: el del modelo, o la frase sin ella si el modelo no dio uno."""
        raw = str(data.get("title") or "").strip()
        title = raw
        if raw:
            inside = recurrence.parse(raw)
            if isinstance(inside, (Parsed, AskDays)):
                title = _cut(raw, inside.span)
        else:
            title = _cut(source, parsed.span)
        title = (title or raw or source.strip())[:200]
        return title[0].upper() + title[1:] if title and title != raw else title

    def create_from_phrase(self, data: dict[str, Any], source: str, parsed: Parsed) -> Reply:
        """Crea la serie (y su primera copia si toca hoy) con lo que dijo la frase y responde (RF-8)."""
        now = self._now()
        today = now.date()
        category = (
            self.store.scope_category() or self.assistant._clean_category(data.get("category")) or "personal"
        )  # RF-14: la categoría de la tarjeta manda; vacía, «personal».
        month_day = (parsed.month_day or today.day) if parsed.kind == "monthday" else None
        rule = Rule(parsed.kind, parsed.every, parsed.weekdays, month_day, parsed.mode, today)
        anchor, first = recurrence.first_appearance(rule, today)
        rule = replace(rule, anchor=anchor)
        steps = clean_subtasks(data.get("subtasks"))
        remind_at = _hhmm(data.get("time"))
        repeat = clean_repeat(data.get("repeat_minutes")) or repeat_in_text(source) or None
        series = self.store.add_series(
            int(now.timestamp()),
            title=self._title(data, source, parsed),
            category=category,
            urgency=self.assistant._clean_urgency(data.get("urgency")) or "media",
            steps=steps,
            kind=rule.kind,
            every=rule.every,
            weekdays=",".join(str(day) for day in rule.weekdays) or None,
            month_day=rule.month_day,
            mode=rule.mode,
            remind_at=f"{remind_at:%H:%M}" if remind_at else None,
            deadline_days=parsed.deadline_days,
            repeat_minutes=repeat,
            anchor=anchor.isoformat(),
            next_on=first.isoformat(),
            paused=0,
        )
        if first == today:
            copy = self.appear(series, today, by_user=True)
            if copy is not None:
                self.assistant._remember_last(copy)
        return self.reply(self._created_text(series, rule, first, today, steps))

    @staticmethod
    def _created_text(series: dict[str, Any], rule: Rule, first: date, today: date, steps: Any) -> str:
        """La respuesta al crear una serie, desde una frase o desde el formulario."""
        when = "hoy (ya está en tus pendientes)" if first == today else recurrence.short_day(first)
        lines = [
            f"🔁 Listo, nueva recurrente: {series['title']}",
            f"{recurrence.interval_text(rule)} · {recurrence.mode_text(rule)}",
            f"Primera: {when}.",
        ]
        if steps:
            lines.append("Pasos: " + ", ".join(steps) + ".")
        return "\n".join(lines)

    # --- Cerrar y reabrir (RF-22 a RF-24, RF-29, RF-34, RF-50) ---

    def on_closed(self, task: Task, status: str, now: datetime) -> None:
        """Gancho de cierre de una principal: calcula cuándo vuelve la serie (también con el interruptor apagado).

        Completar y cancelar «Solo esta vez» cuentan igual.
        """
        if task.series_id is None:
            return
        series = self.store.get_series(task.series_id)
        if series is None or series["last_copy_id"] != task.id:
            return
        today = now.date()
        self.store.update_series(
            series["id"], int(now.timestamp()),
            last_closed_on=today.isoformat(), next_on=recurrence.after_close(rule_of(series), today).isoformat(),
        )

    def on_reopened(self, task: Task) -> None:
        """Una copia vuelve a pendiente (RF-29): la más reciente queda activa; si no, se desvincula."""
        if task.series_id is None:
            return
        series = self.store.get_series(task.series_id)
        if series is not None and series["last_copy_id"] == task.id:
            self.store.update_series(series["id"], self._stamp(), next_on=None)
        else:
            self.store.update_task(task.id, self._stamp(), series_id=None)

    # --- Cancelar y editar la copia activa (RF-33 a RF-37, RF-39, RF-41, RF-64 a RF-67) ---

    def live_copy(self, task_id: int) -> tuple[Task, dict[str, Any]] | None:
        """La copia y su serie si la copia sigue siendo la activa de una serie en curso (RF-67)."""
        task = self.store.get_task(task_id)
        if task is None or task.status != "pending" or task.parent_id is not None or task.series_id is None:
            return None
        series = self.store.get_series(task.series_id)
        if series is None or series["paused"] or series["last_copy_id"] != task.id:
            return None
        return task, series

    def _late(self) -> Reply:
        return self.reply("Esa tarea ya cambió")

    def _ask(self, kind: str, task_id: int, **extra: Any) -> None:
        """Guarda la pregunta sin botones del canal actual (una sola a la vez)."""
        self.store.kv_set(
            QUESTION_KEY,
            json.dumps(
                {"channel": self.assistant.channel, "kind": kind, "id": task_id,
                 "expires": self._stamp() + QUESTION_SECONDS, **extra},
                ensure_ascii=False,
            ),
        )

    def button_hooks(self) -> dict[str, Callable[[int], Reply]]:
        """Los botones de las preguntas de cancelar y editar, para `Assistant.button_hooks`."""
        return {
            "rcancel1": self.cancel_once, "rcancelall": self.cancel_forever,
            "redit1": self._edit_once, "reditall": self._edit_forward,
        }

    def cancel_guard(self, task: Task) -> Reply | None:
        """Gancho de `Assistant._finish`: cancelar una copia activa pregunta antes (RF-33, RF-36)."""
        if not self.enabled or (live := self.live_copy(task.id)) is None:
            return None  # Se cancela; `on_closed` lo cuenta como «Solo esta vez» (RF-50).
        if self.assistant.channel == "telegram":
            return self.reply(
                f"«{task.title}» es recurrente (🔁 {recurrence.interval_text(rule_of(live[1]))}). "
                "¿La cancelo solo esta vez o para siempre?",
                [[("Solo esta vez", f"rcancel1:{task.id}"), ("Para siempre", f"rcancelall:{task.id}")]],
            )
        self._ask("cancel", task.id)
        return self.reply("¿Solo esta vez o para siempre?", awaits_answer=True)

    def _cancelled(self, headline: str, rest: list[str]) -> Reply:
        return self.reply("\n".join([headline, *rest]), spoken="\n".join([headline.replace("🗑 ", ""), *rest]))

    def cancel_once(self, task_id: int) -> Reply:
        """«Solo esta vez»: cancela la copia y la serie sigue (RF-34)."""
        if (live := self.live_copy(task_id)) is None:
            return self._late()
        closed = self.assistant._finish(task_id, "cancelled", guarded=False)
        series = self.store.get_series(live[1]["id"])
        headline = f"🗑 Cancelada solo esta vez: {live[0].title}."
        if series is not None and series["next_on"]:
            next_on = date.fromisoformat(series["next_on"])
            if recurrence._uses_completion(rule_of(series)):
                days = max((next_on - self._now().date()).days, 0)
                headline += f" Vuelve en {days} {'día' if days == 1 else 'días'}."
            else:
                headline += f" Vuelve el {recurrence.short_day(next_on)}."
        return self._cancelled(headline, closed.text.splitlines()[1:])

    def cancel_forever(self, task_id: int) -> Reply:
        """«Para siempre»: cancela la copia y elimina la serie (RF-35)."""
        if (live := self.live_copy(task_id)) is None:
            return self._late()
        closed = self.assistant._finish(task_id, "cancelled", guarded=False)
        self.store.delete_series(live[1]["id"])
        return self._cancelled(
            f"🗑 Cancelada: {live[0].title}. La serie terminó: no vuelve más.", closed.text.splitlines()[1:]
        )

    def edit_hook(self, task: Task, changes: dict[str, Any]) -> Reply | None:
        """Gancho de `Assistant._edit`: un cambio de título, categoría, urgencia o Insistir pregunta (RF-39)."""
        asked = {name: value for name, value in changes.items() if name in FORWARD_FIELDS}
        if not self.enabled or not asked or self.live_copy(task.id) is None:
            return None
        if self.assistant.channel == "telegram":
            self.store.kv_set(f"{EDIT_KEY}{task.id}", json.dumps(asked, ensure_ascii=False))
            return self.reply(
                "¿Solo esta vez o también las próximas?",
                [[("Solo esta vez", f"redit1:{task.id}"), ("También las próximas", f"reditall:{task.id}")]],
            )
        self._ask("edit", task.id, changes=asked)
        return self.reply("¿Solo esta vez o también las próximas?", awaits_answer=True)

    def forward_changes(self, task_id: int, changes: dict[str, Any]) -> Reply:
        """«También las próximas»: pasa el cambio a la plantilla, sin tocar pasos ni fechas (RF-37, RF-40)."""
        if (live := self.live_copy(task_id)) is None:
            return self._late()
        fields = {name: value for name, value in changes.items() if name in FORWARD_FIELDS}
        if fields:
            self.store.update_series(live[1]["id"], self._stamp(), **fields)
        return self.reply("Listo: las próximas también saldrán así.")

    def _edit_once(self, task_id: int) -> Reply:
        key = f"{EDIT_KEY}{task_id}"
        if not self.store.kv_get(key) or self.live_copy(task_id) is None:
            return self._late()
        self.store.kv_set(key, "")
        return self.reply(KEPT_IN_COPY)

    def _edit_forward(self, task_id: int) -> Reply:
        key = f"{EDIT_KEY}{task_id}"
        raw = self.store.kv_get(key)
        if not raw or self.live_copy(task_id) is None:
            return self._late()
        self.store.kv_set(key, "")
        return self.forward_changes(task_id, json.loads(raw))

    # --- Preguntas sin botones (RF-64, RF-65) ---

    def _take_question(self, channel: str) -> dict[str, Any] | None:
        """La pregunta pendiente del canal, ya consumida; None si no hay o es de otro canal."""
        raw = self.store.kv_get(QUESTION_KEY)
        if not raw:
            return None
        question = json.loads(raw)
        if question.get("channel") != channel:
            return None
        self.store.kv_set(QUESTION_KEY, "")
        return question

    @staticmethod
    def _unanswered(question: dict[str, Any]) -> str:
        return {"cancel": "No cancelé nada.", "edit": KEPT_IN_COPY}.get(question["kind"], "No creé la recurrente.")

    def answer_hook(self, text: str, reference: datetime) -> Reply | str | None:
        """Gancho de `Assistant._handle_text`: ¿la frase contesta la pregunta pendiente de este canal?

        Devuelve la respuesta, un texto de nota si no lo era (la frase sigue como orden normal) o None.
        """
        if (question := self._take_question(self.assistant.channel)) is None:
            return None
        if int(reference.timestamp()) > question["expires"]:
            return self._unanswered(question)
        kind = question["kind"]
        if kind == "days":
            days = recurrence.days_answer(text)
            return self._create_with_days(question["draft"], days) if days else self._unanswered(question)
        answer = recurrence.answer_kind(text, kind)
        if answer is None:
            return self._unanswered(question)
        if answer == "once":
            return self.cancel_once(question["id"]) if kind == "cancel" else self.reply(KEPT_IN_COPY)
        if answer == "forever":
            return self.cancel_forever(question["id"])
        return self.forward_changes(question["id"], question["changes"])

    def expire_question(self, channel: str) -> str | None:
        """El texto de «no se hizo nada» si la pregunta de ese canal sigue sin contestar (RF-65); la da por vencida."""
        question = self._take_question(channel)
        return None if question is None else self._unanswered(question)

    def _create_with_days(self, draft: dict[str, Any], days: tuple[int, ...]) -> Reply | str:
        """Crea la serie de «dos veces por semana» con los días que dijo el usuario (RF-64)."""
        source = draft["source"]
        asked = recurrence.parse(source)
        if isinstance(asked, AskDays):
            names = " y ".join(recurrence._DAY_NAMES[day] for day in sorted(set(days)))
            source = f"{source[: asked.span[1]]} {names}{source[asked.span[1]:]}"
        found = recurrence.parse(source)
        if not isinstance(found, Parsed):
            return self._unanswered({"kind": "days"})
        return self.create_from_phrase(draft["data"], source, found)

    # --- Marca en las vistas (RF-48) ---

    def task_mark(self, task: Task) -> str:
        """« · 🔁 cada 5 días» en una copia activa; solo « · 🔁» en una terminada; nada si no está vinculada."""
        if not self.enabled or task.series_id is None:
            return ""
        series = self.store.get_series(task.series_id)
        if series is None:
            return ""
        if task.status != "pending":
            return " · 🔁"
        return f" · 🔁 {recurrence.interval_text(rule_of(series))}"

    # --- La página: datos y acciones por /tasks (RF-15, RF-33, RF-35, RF-42 a RF-47, RF-57 a RF-59, RF-70, RF-71) ---

    def snapshot(self) -> dict[str, Any]:
        """`recurring: {enabled, series}` para el GET de `/tasks`: en curso por próxima aparición y luego las pausadas."""
        today = self._now().date()
        rows = []
        for series in self.store.series_list():
            rule = rule_of(series)
            next_on = date.fromisoformat(series["next_on"]) if series["next_on"] else None
            copy = self.active_copy(series["id"])
            active_on = datetime.fromtimestamp(copy.due_at, self._now().tzinfo).date() if copy and copy.due_at else None
            if series["paused"]:
                next_sort = LAST_SORT
            elif copy is not None:
                next_sort = recurrence.upcoming(rule, today).isoformat()
            else:
                next_sort = series["next_on"] or LAST_SORT
            rows.append({
                "id": series["id"], "title": series["title"], "category": series["category"],
                "urgency": series["urgency"], "steps": list(series["steps"]), "kind": series["kind"],
                "every": series["every"], "weekdays": list(rule.weekdays), "month_day": series["month_day"],
                "mode": series["mode"], "remind_at": series["remind_at"], "deadline_days": series["deadline_days"],
                "repeat_minutes": series["repeat_minutes"], "paused": bool(series["paused"]),
                "interval_text": recurrence.interval_text(rule), "mode_text": recurrence.mode_text(rule),
                "state_text": recurrence.state_text(rule, bool(series["paused"]), next_on, active_on, today),
                "next_sort": next_sort,
            })
        rows.sort(key=lambda row: (row["paused"], row["next_sort"], row["title"].casefold(), row["id"]))
        return {"recurring": {"enabled": self.enabled, "series": rows}}

    def apply(self, payload: Any) -> dict[str, Any]:
        """Una acción de la página sobre las series; `FormError` (con `field`) o `ValueError` si no es válida."""
        if not isinstance(payload, dict):
            raise ValueError("Solicitud inválida.")
        handler = {
            "series_create": self._series_create, "series_update": self._series_update,
            "series_pause": self._series_pause, "series_resume": self._series_resume,
            "series_delete": self._series_delete, "copy_cancel": self._copy_cancel,
            "question_expired": self._question_expired,
        }.get(payload.get("action"))  # type: ignore[arg-type]
        if handler is None:
            raise ValueError("Acción desconocida.")
        return {"ok": True, "message": handler(payload)}

    def _form(self, payload: dict[str, Any]) -> recurrence.FormRule:
        """El formulario validado; la categoría debe existir («personal» si va vacía, P3)."""
        form = recurrence.rule_from_form(payload)
        category = self.assistant._clean_category(form.category)
        if category is None and form.category != "personal":
            raise FormError("category", "Esa categoría no existe. Elige una de la lista.")
        return replace(form, category=category or "personal")

    @staticmethod
    def _form_fields(form: recurrence.FormRule) -> dict[str, Any]:
        return {
            "title": form.title[:200], "category": form.category, "urgency": form.urgency, "steps": list(form.steps),
            "kind": form.kind, "every": form.every, "weekdays": ",".join(str(d) for d in form.weekdays) or None,
            "month_day": form.month_day, "mode": form.mode,
            "remind_at": f"{form.remind_at:%H:%M}" if form.remind_at else None,
            "deadline_days": form.deadline_days, "repeat_minutes": form.repeat_minutes,
        }

    def _series_of(self, payload: dict[str, Any]) -> dict[str, Any]:
        raw = payload.get("id")
        series = self.store.get_series(raw) if isinstance(raw, int) and not isinstance(raw, bool) else None
        if series is None:
            raise ValueError("Esa serie ya no existe. Recarga la página.")
        return series

    def _series_create(self, payload: dict[str, Any]) -> str:
        if not self.enabled:
            raise ValueError("Las tareas recurrentes están apagadas en Ajustes.")
        form = self._form(payload)
        today = self._now().date()
        rule = Rule(form.kind, form.every, form.weekdays, form.month_day, form.mode, today)
        anchor, first = recurrence.first_appearance(rule, today)
        series = self.store.add_series(
            self._stamp(), **self._form_fields(form), anchor=anchor.isoformat(), next_on=first.isoformat(), paused=0
        )
        if first == today:
            self.appear(series, today, by_user=True)  # Sin ⏰ si su hora ya pasó (RF-71).
        return self._created_text(series, replace(rule, anchor=anchor), first, today, form.steps)

    def _series_update(self, payload: dict[str, Any]) -> str:
        series = self._series_of(payload)
        form = self._form(payload)
        today = self._now().date()
        old = rule_of(series)
        new = Rule(form.kind, form.every, form.weekdays, form.month_day, form.mode, old.anchor)
        fields = self._form_fields(form)
        changed = (old.kind, old.every, tuple(sorted(old.weekdays)), old.month_day, old.mode) != (
            new.kind, new.every, new.weekdays, new.month_day, new.mode
        )
        next_on: date | None = None
        if changed:  # RF-43: se recalcula desde la última copia; la copia activa no se toca.
            last_copy_on = date.fromisoformat(series["last_copy_on"]) if series["last_copy_on"] else None
            last_closed_on = date.fromisoformat(series["last_closed_on"]) if series["last_closed_on"] else None
            anchor, next_on = recurrence.on_edit(
                new, last_copy_on, last_closed_on, self.active_copy(series["id"]) is not None,
                last_copy_on is not None, today,
            )
            fields.update(anchor=anchor.isoformat(), next_on=next_on.isoformat() if next_on else None)
        saved = self.store.update_series(series["id"], self._stamp(), **fields)
        message = f"Serie guardada: {saved['title']}."  # type: ignore[index]
        if (
            changed and next_on == today and self.enabled and not series["paused"]
            and self.appear(saved, today, by_user=True) is not None  # type: ignore[arg-type]
        ):
            message += " La copia de hoy ya está en tus pendientes."  # RF-70
        return message

    def _series_pause(self, payload: dict[str, Any]) -> str:
        series = self._series_of(payload)
        self.store.update_series(series["id"], self._stamp(), paused=1)
        return f"Serie en pausa: {series['title']}."

    def _series_resume(self, payload: dict[str, Any]) -> str:
        series = self._series_of(payload)
        today = self._now().date()
        has_active = self.active_copy(series["id"]) is not None
        next_on = date.fromisoformat(series["next_on"]) if series["next_on"] else None
        resumed = recurrence.on_resume(rule_of(series), next_on, today, has_active)  # RF-45
        saved = self.store.update_series(
            series["id"], self._stamp(), paused=0, next_on=resumed.isoformat() if resumed else None
        )
        message = f"Serie reanudada: {series['title']}."
        if self.enabled and not has_active and resumed == today and self.appear(saved, today, by_user=True):  # type: ignore[arg-type]
            message += " La copia de hoy ya está en tus pendientes."
        return message

    def _series_delete(self, payload: dict[str, Any]) -> str:
        series = self._series_of(payload)
        self.store.delete_series(series["id"])  # La copia activa queda pendiente y desvinculada (RF-46).
        self.store.kv_set(f"{APPEARED_KEY}{series['id']}", "")
        return f"Serie eliminada: {series['title']}."

    def _copy_cancel(self, payload: dict[str, Any]) -> str:
        """El botón de borrar de una copia activa: cancela, nunca borra (RF-33, RF-35)."""
        raw = payload.get("id")
        task = self.store.get_task(raw) if isinstance(raw, int) and not isinstance(raw, bool) else None
        series = self.store.get_series(task.series_id) if task is not None and task.series_id is not None else None
        if (
            task is None or series is None or task.status != "pending" or task.parent_id is not None
            or task.deleted_at is not None or series["last_copy_id"] != task.id
        ):
            raise ValueError("Esa tarea ya cambió. Recarga la página.")
        scope = payload.get("scope")
        if scope not in ("once", "forever"):
            raise ValueError("Elige si la cancelas solo esta vez o para siempre.")
        if self.enabled and not series["paused"]:
            return (self.cancel_once if scope == "once" else self.cancel_forever)(task.id).text
        # Con el interruptor apagado o la serie en pausa no se pregunta: cuenta como «Solo esta vez».
        return self.assistant._finish(task.id, "cancelled", guarded=False).text

    def _question_expired(self, payload: dict[str, Any]) -> str:
        return self.expire_question("page") or ""
