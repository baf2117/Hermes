"""Lógica de Hermes: convierte mensajes en acciones validadas sobre las tareas."""
from __future__ import annotations

import contextvars
import dataclasses
import json
import logging
import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta
from typing import Any, Callable
from urllib.parse import urlsplit

from . import spoken
from .config import Config
from .extras import Extras
from .llm import DAY_NAMES, LLMError
from .speakers import DEFAULT_VOICES, VOICE_HELP, VOICE_KEY, describe_voice
from .store import MailNote, STOPWORDS, Store, Task
from .websearch import SearchError

log = logging.getLogger(__name__)

MONTHS = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")
URGENCY_MARK = {"alta": "🔴", "media": "🟡", "baja": "🟢"}
URGENCIES = ("baja", "media", "alta")
LAST_TASK_KEY = "last_task_id"
HISTORY_TURNS = 6

HELP_TEXT = (
    "Escríbeme lo que necesitas recordar, por ejemplo:\n"
    "«recuérdame pagar la luz el viernes a las 9»\n\n"
    "Comandos:\n"
    "/tareas: todas las pendientes\n"
    "/hoy: resumen de hoy\n"
    "/hecho 3: marca la tarea 3 como hecha\n"
    "/borrar 3: cancela la tarea 3\n"
    "/urgente 3: marca la tarea 3 como urgente\n"
    "/sub 3 empacar libros: agrega un paso a la tarea 3\n"
    "/insistir 3 30: te insisto con el aviso de la tarea 3 cada 30 min hasta que esté hecha (0 lo detiene)\n"
    "/lista súper: muestra una lista; /lista súper: leche, pan agrega; /listas las enumera\n"
    "/habito tomar agua 08:00: crea un hábito diario; /habitos muestra tus rachas\n"
    "/espero que Juan mande el contrato: te pregunto en unos días si ya llegó\n"
    "/fechas: cumpleaños y aniversarios que recuerdo\n"
    "/gastos: lo que llevas gastado este mes (/gastos octubre, /gastos gasolina); /garantias las vigentes\n"
    "/presupuesto: cómo vas este mes; /presupuesto comida 1000 lo fija\n"
    "/pagos: luz, internet y suscripciones que vienen; «pagué la luz 345» lo anota\n"
    "/plan: te propongo un orden con horas para lo que urge hoy\n"
    "/correos: lo que te toca contestar y lo que te deben contestar\n"
    "/buscar Carlos o «¿qué sabes de Carlos?»: todo lo que tengo de alguien o de un tema\n"
    "Mándame un enlace y lo guardo con su resumen; /leer muestra lo pendiente\n"
    "Mándame la foto de un recibo y lo guardo como gasto\n"
    "/silencio 2h: no te aviso durante ese tiempo (/silencio off lo quita)\n"
    "/sesiones: quién tiene abierta tu página, y cerrarlas\n"
    "/noche y /semana: el cierre del día y la revisión de la semana\n"
    "/voz: cambia la voz con la que te contesto en casa\n"
    "/memoria: lo que recuerdo de ti\n"
    "/olvidar 2: borra el dato 2 de mi memoria\n"
    "/ayuda: este mensaje\n\n"
    "También puedes mandarme notas de voz, o decirlo con tus palabras: «agrega leche a la lista del súper», "
    "«mi mamá cumple el 3 de marzo», «nuevo hábito: leer a las 9 de la noche», "
    "«estoy esperando que Juan me mande el contrato», «no me molestes hasta las 3»."
)
STALE_DAYS = 14
MAX_IN_SECTION = 6
_BOLD = re.compile(r"(\*\*|__)(.+?)\1")
_EMPHASIS = re.compile(r"(?<![\w*])\*(?!\s)([^*\n]+?)(?<!\s)\*(?![\w*])")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+", re.MULTILINE)
_BULLET = re.compile(r"^(\s*)[*-]\s+", re.MULTILINE)


def plain_text(text: str) -> str:
    """Quita el formato Markdown que el modelo a veces agrega: en Telegram se vería como asteriscos sueltos."""
    text = _BOLD.sub(r"\2", text)
    text = _EMPHASIS.sub(r"\1", text)
    text = _HEADING.sub("", text)
    text = _BULLET.sub(r"\1• ", text)
    return text.replace("`", "")

TIME_HINT = re.compile(
    r"\d|\b(hoy|ma[ñn]ana|pasado|lunes|martes|mi[ée]rcoles|jueves|viernes|s[áa]bado|domingo|semana|mes|"
    r"enero|febrero|marzo|abril|mayo|junio|julio|agosto|septiembre|octubre|noviembre|diciembre|"
    r"mediod[íi]a|medianoche|noche|tarde|a las|a la una|horas?|minutos?)\b",
    re.IGNORECASE,
)
UPCOMING_HINT = re.compile(
    r"\b(cu[áa]ndo|pr[óo]xim[oa]s?|siguientes?|calendario|agenda|horarios?|fechas?|juega|juegan)\b", re.IGNORECASE
)
LIVE_INFO_HINT = re.compile(
    r"\b(juega|juegan|partidos?|marcador|clima|pron[óo]stico|noticias|d[óo]lar)\b", re.IGNORECASE
)
# El modelo a veces copia la fecha de inicio como vencimiento; solo se acepta si el mensaje habla de un límite.
DEADLINE_HINT = re.compile(
    r"\b(venc\w*|l[íi]mite|plazo|antes de(l)?|a m[áa]s tardar|tiene que estar|debe estar|entreg\w*|hasta el)\b",
    re.IGNORECASE,
)
# Si pide un aviso o habla de empezar, la fecha que dio es el inicio aunque también mencione un límite.
START_HINT = re.compile(r"\b(empie\w*|empez\w*|inici\w*|comienz\w*|arranc\w*|recu[ée]rd\w*|av[íi]s\w*)\b", re.IGNORECASE)
DEFAULT_DEADLINE_TIME = time(18, 0)  # "Vence el viernes" sin hora: al final de la jornada.
BULK_CANCEL_KEY = "bulk_cancel_request"
BULK_CANCEL_SECONDS = 300
BULK_CANCEL_REQUEST = re.compile(r"\b(cancel\w*|borr\w*|elimin\w*|quit\w*)\b.*\b(pendientes|tareas|todas|todos|todo)\b")
CONFIRM_YES = re.compile(r"si|si,? (cancelalas?|borralas?|confirmo|dale|por favor)|confirmo|dale|hazlo|adelante")
CONFIRM_NO = re.compile(r"no|no,? (gracias|las cancelas?)|mejor no|dejalo|dejalas")
_LOW_URGENCY = re.compile(r"\b(no (es|era|está) urgente|sin prisa|no corre prisa|prioridad baja|baja prioridad)\b")
_HIGH_URGENCY = re.compile(r"\b(urgente|prioridad alta|alta prioridad|muy importante)\b")
_TASK_WORDS = frozenset(
    "tarea tareas pendiente pendientes urgente urgencia prioridad importante cambia cambiala cambiar ponla "
    "ponle poner marca marcala tiene tienen debe deben como".split()
)


def _plain(text: str) -> str:
    return "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")


MIN_REPEAT_MINUTES = 5
MAX_REPEAT_MINUTES = 24 * 60
_NUMBERS = {"un": 1, "una": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "diez": 10, "quince": 15, "veinte": 20}
_REPEAT_EVERY = re.compile(
    r"\bcada\s+(?:(media)\s+hora|(\d+|un|una|dos|tres|cuatro|cinco|diez|quince|veinte)?\s*(minutos?|min|horas?)\b)"
)
_STOP_REPEATING = re.compile(
    r"\b(deja de (repetir|insistir)\w*|no (me |te )?(lo |la |los |las )?(repitas|insistas)|sin repetir|no lo repitas mas)\b"
)


MAX_SUBTASKS = 15


def clean_subtasks(value: Any) -> list[str]:
    if not isinstance(value, list):
        return []
    steps = [str(item).strip()[:200] for item in value if isinstance(item, str) and item.strip()]
    return list(dict.fromkeys(steps))[:MAX_SUBTASKS]


def format_interval(minutes: int | None) -> str:
    if not minutes:
        return ""
    if minutes % 60 == 0:
        hours = minutes // 60
        return "cada hora" if hours == 1 else f"cada {hours} h"
    return f"cada {minutes} min"


def clean_repeat(value: Any) -> int | None:
    """Minutos entre repeticiones; 0 significa dejar de repetir; None si no se pidió nada."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return 0 if value == 0 else min(max(value, MIN_REPEAT_MINUTES), MAX_REPEAT_MINUTES)


def repeat_in_text(text: str) -> int | None:
    plain = _plain(text)
    if _STOP_REPEATING.search(plain):
        return 0
    match = _REPEAT_EVERY.search(plain)
    if not match:
        return None
    if match.group(1):
        return 30
    amount = match.group(2) or "1"
    number = int(amount) if amount.isdigit() else _NUMBERS[amount]
    return clean_repeat(number * (60 if match.group(3).startswith("hora") else 1))


def requested_urgency(text: str) -> str | None:
    plain = _plain(text)
    if _LOW_URGENCY.search(plain):
        return "baja"
    return "alta" if _HIGH_URGENCY.search(plain) else None


def significant_words(text: str) -> set[str]:
    return {w for w in re.findall(r"\w{4,}", _plain(text)) if w not in STOPWORDS and w not in _TASK_WORDS}


MEMORY_FACTS = 6
MEMORY_MESSAGES = 3
FALLBACK_FACTS = 8


# Verdadero mientras se atiende una orden dicha en voz alta: el modelo redacta para ser escuchado.
_SPOKEN = contextvars.ContextVar("hermes_spoken", default=False)
_CHANNEL = contextvars.ContextVar("hermes_channel", default="telegram")

def mail_tag(note: MailNote) -> str:
    """Marca de qué cuenta vino un correo cuando no es la personal: "[trabajo] "."""
    return "" if note.account == "personal" else f"[{note.account}] "


MAIL_OPEN_HOURS = 48  # El resumen lista los correos importantes de este lapso que siguen sin atender.
MAX_MAILS_IN_SUMMARY = 5


@dataclass
class Reply:
    text: str
    buttons: list[list[tuple[str, str]]] = field(default_factory=list)
    spoken: str | None = None  # Cómo decirlo en voz alta; si falta, se lee `text`.
    awaits_answer: bool = False  # Hizo una pregunta sin botones: la voz en casa escucha la respuesta.


class DueProblem(Exception):
    pass


def reminder_buttons(task_id: int) -> list[list[tuple[str, str]]]:
    return [
        [("✅ Hecho", f"done:{task_id}"), ("⏰ +1 h", f"snooze:{task_id}")],
        [("📅 Mañana", f"tomorrow:{task_id}"), ("📅 Lunes", f"monday:{task_id}")],
    ]


def buttons_for(task: Task) -> list[list[tuple[str, str]]]:
    """Los botones de un aviso: lo que se espera de otra persona pregunta si llegó, no si está hecho."""
    if task.kind == "waiting":
        return [[("✅ Ya llegó", f"done:{task.id}"), ("⏰ 3 días más", f"wait3:{task.id}")]]
    return reminder_buttons(task.id)


def review_buttons(task_id: int) -> list[list[tuple[str, str]]]:
    return [[("✅ Hecho", f"done:{task_id}"), ("📅 Lunes", f"monday:{task_id}"), ("🗑 Cancelar", f"cancel:{task_id}")]]


class Assistant:
    def __init__(
        self,
        store: Store,
        llm: Any,
        config: Config,
        now: Callable[[], datetime] | None = None,
        search: Any = None,
    ):
        self.store = store
        self.llm = llm
        self.config = config
        self.search = search
        self._now = now or (lambda: datetime.now().astimezone())
        self.extras = Extras(store, config, self._now, Reply)
        self.weather: Callable[[], str] | None = None  # Línea del clima para el resumen de la mañana.
        self.agenda: Callable[[datetime], list[str]] | None = None  # Eventos del calendario de un día.
        # Botones y comandos que atienden otras partes de Hermes, como la seguridad de la página.
        self.button_hooks: dict[str, Callable[[int], Reply]] = {}
        self.command_hooks: dict[str, Callable[[str], Reply]] = {}
        # Frases que atienden otras partes (p. ej. «¿cuánto gasté este mes?») y líneas extra del resumen de la mañana.
        self.text_hooks: list[Callable[[str, datetime], Reply | None]] = []
        self.summary_hooks: list[Callable[[date], list[str]]] = []
        # Ganchos genéricos de otras partes (p. ej. las tareas recurrentes); vacíos, todo responde como siempre.
        self.answer_hooks: list[Callable[[str, datetime], Reply | str | None]] = []
        self.create_hooks: list[Callable[[dict[str, Any], str, datetime], Reply | None]] = []
        self.cancel_guards: list[Callable[[Task], Reply | None]] = []
        self.finish_hooks: list[Callable[[Task, str, datetime], None]] = []
        self.edit_hooks: list[Callable[[Task, dict[str, Any]], Reply | None]] = []
        self.task_mark: Callable[[Task], str] | None = None  # Marca extra de una tarea, p. ej. « · 🔁 cada 5 días».

    @property
    def channel(self) -> str:
        """Por dónde llegó la orden que se atiende: telegram, page o home."""
        return _CHANNEL.get()

    # --- Presentación ---

    def format_due(self, due_at: int | None, all_day: bool = False) -> str:
        if due_at is None:
            return "sin fecha"
        moment = datetime.fromtimestamp(due_at, self._now().tzinfo)
        if all_day:  # Una copia con solo el día no tiene hora.
            days = (moment.date() - self._now().date()).days
            if days in (0, 1):
                return "Hoy" if days == 0 else "Mañana"
            return f"{DAY_NAMES[moment.weekday()][:3]} {moment.day} {MONTHS[moment.month - 1]}"
        return f"{DAY_NAMES[moment.weekday()]} {moment.day} {MONTHS[moment.month - 1]}, {moment:%H:%M}"

    def format_when(self, task: Task) -> str:
        if task.deadline_at is None:
            return self.format_due(task.due_at, bool(task.all_day))
        deadline = f"vence {self.format_due(task.deadline_at)}"
        return deadline if task.due_at is None else f"{self.format_due(task.due_at, bool(task.all_day))} → {deadline}"

    def _mark(self, task: Task) -> str:
        return self.task_mark(task) if self.task_mark else ""

    def format_task(self, task: Task) -> str:
        repeat = f" · 🔔 {format_interval(task.repeat_minutes)}" if task.repeat_minutes else ""
        return (
            f"{URGENCY_MARK[task.urgency]} #{task.id} {task.title}\n"
            f"     {task.category} · {self.format_when(task)}{repeat}{self._mark(task)}"
        )

    def reminder_text(self, task: Task, now: datetime, repeated: bool = False) -> str:
        if task.kind == "waiting":
            return f"⏳ ¿Ya llegó? {task.title}.\nSi todavía no, te vuelvo a preguntar en 3 días."
        prefix = "🔔 Sigue pendiente:" if repeated else "⏰"
        text = f"{prefix} {URGENCY_MARK[task.urgency]} {task.title}\n{task.category} · urgencia {task.urgency}{self._mark(task)}"
        if repeated:
            text += f"\nTe insisto {format_interval(task.repeat_minutes)} hasta que lo marques como hecho."
        elif task.due_at is not None and now.timestamp() - (task.overdue_from if task.all_day else task.due_at) > 120:
            text += f"\nAtrasado: era para {self.format_due(task.due_at, bool(task.all_day))}."
        if task.deadline_at is not None and task.deadline_at > now.timestamp():
            text += f"\nVence {self.format_due(task.deadline_at)}."
        return text

    def deadline_text(self, task: Task) -> str:
        return (
            f"⌛ Venció: {URGENCY_MARK[task.urgency]} {task.title}\n"
            f"{task.category} · era para {self.format_due(task.deadline_at)}.\n"
            "¿Ya la hiciste? Si no, sigue en tus pendientes."
        )

    def deadline_warning_text(self, task: Task, now: datetime) -> str:
        remaining = (task.deadline_at or 0) - now.timestamp()
        lead = "Vence en menos de una hora" if remaining <= 3600 else "Vence en menos de un día"
        return (
            f"⌛ {lead}: {URGENCY_MARK[task.urgency]} {task.title}\n"
            f"{task.category} · vence {self.format_due(task.deadline_at)}."
        )

    def _extra_lines(self, now: datetime) -> list[str]:
        """Clima y agenda del día, si están configurados. Un fallo aquí nunca tumba el resumen."""
        lines: list[str] = []
        try:
            if self.weather is not None and (line := self.weather()):
                lines.append(line)
        except Exception as exc:
            log.warning("No se pudo leer el clima: %s", exc)
        try:
            if self.agenda is not None and (events := self.agenda(now)):
                lines.append("Agenda de hoy:\n" + "\n".join(f"• {event}" for event in events))
        except Exception as exc:
            log.warning("No se pudo leer el calendario: %s", exc)
        return lines

    def build_evening(self) -> str:
        """Cierre del día: lo hecho, lo que quedó y lo que viene mañana."""
        now = self._now()
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)
        tomorrow_end = (start + timedelta(days=2)).timestamp()
        day_end = (start + timedelta(days=1)).timestamp()
        done = [t for t in self.store.recently_finished(int(start.timestamp())) if t["status"] == "done"]
        pending = [t for t in self.store.pending_tasks() if t.kind == "task"]
        left = [t for t in pending if t.overdue_from is not None and t.overdue_from < day_end]
        ahead = [t for t in pending if t.overdue_from is not None and day_end <= t.overdue_from < tomorrow_end]
        parts = ["Cierre del día."]
        if done:
            titles = ", ".join(t["title"] for t in done[:MAX_IN_SECTION])
            parts.append(f"\n✅ Hoy completaste {len(done)}: {titles}" + ("…" if len(done) > MAX_IN_SECTION else ""))
        for label, tasks in (("Quedó pendiente", left), ("Mañana", ahead)):
            if tasks:
                listing = "\n".join(self.format_task(t) for t in tasks[:MAX_IN_SECTION])
                more = f"\n… y {len(tasks) - MAX_IN_SECTION} más" if len(tasks) > MAX_IN_SECTION else ""
                parts.append(f"\n{label}:\n{listing}{more}")
        missing = [habit["title"] for habit, marked, _ in self.extras.habit_status(now.date()) if not marked]
        if missing:
            parts.append("\nHábitos sin marcar hoy: " + ", ".join(missing))
        celebrations = [line for line in self.extras.date_lines(now.date()) if line.split()[1] == "Mañana"]
        if celebrations:
            parts.append("\n" + "\n".join(celebrations))
        if len(parts) == 1:
            parts.append("No quedó nada pendiente de hoy. Descansa.")
        return "\n".join(parts)

    def build_weekly(self) -> tuple[str, list[Task]]:
        """Revisión de la semana y las tareas olvidadas, que se mandan aparte con botones."""
        now = self._now()
        now_ts = int(now.timestamp())
        pending = [t for t in self.store.pending_tasks() if t.parent_id is None]
        overdue = [t for t in pending if t.overdue_from is not None and t.overdue_from < now_ts]
        coming = [t for t in pending if t.overdue_from is not None and now_ts <= t.overdue_from < now_ts + 7 * 86400]
        stale = self.store.stale_tasks(now_ts - STALE_DAYS * 86400)
        parts = [
            "Revisión de la semana.",
            f"\n✅ Completaste {self.store.finished_count(now_ts - 7 * 86400)} tareas en los últimos 7 días.",
            f"Tienes {len(pending)} pendientes; {len(coming)} con fecha en los próximos 7 días.",
        ]
        if overdue:
            listing = "\n".join(self.format_task(t) for t in overdue[:MAX_IN_SECTION])
            more = f"\n… y {len(overdue) - MAX_IN_SECTION} más" if len(overdue) > MAX_IN_SECTION else ""
            parts.append(f"\nAtrasadas ({len(overdue)}):\n{listing}{more}")
        streaks = [f"{habit['title']} ({run})" for habit, _, run in self.extras.habit_status(now.date()) if run]
        if streaks:
            parts.append("\nRachas de hábitos, en días: " + ", ".join(streaks))
        if stale:
            parts.append(f"\nAbajo van {len(stale)} tareas sin fecha que llevan más de {STALE_DAYS} días sin moverse.")
        return "\n".join(parts), stale

    def stale_text(self, task: Task) -> str:
        return f"🕸 Sin moverse hace más de {STALE_DAYS} días:\n{self.format_task(task)}\n¿La hago, la paso al lunes o la cancelo?"

    def build_summary(self) -> str:
        now = self._now()
        end_of_today = now.replace(hour=23, minute=59, second=59, microsecond=0).timestamp()
        start_of_today = now.replace(hour=0, minute=0, second=0, microsecond=0).timestamp()
        pending = self.store.pending_tasks()
        is_today = lambda ts: ts is not None and start_of_today <= ts <= end_of_today  # noqa: E731
        overdue = [t for t in pending if t.overdue_from is not None and t.overdue_from < start_of_today]
        due_today = [t for t in pending if t not in overdue and is_today(t.deadline_at)]
        today = [t for t in pending if t not in overdue and t not in due_today and is_today(t.due_at)]
        undated_high = [t for t in pending if t.overdue_from is None and t.urgency == "alta"]
        parts = [f"Buen día. Hoy es {DAY_NAMES[now.weekday()]} {now.day} {MONTHS[now.month - 1]}."]
        sections = (("Atrasadas", overdue), ("Vencen hoy", due_today), ("Hoy", today), ("Urgentes sin fecha", undated_high))
        for label, tasks in sections:
            if tasks:
                parts.append(f"\n{label}:\n" + "\n".join(self.format_task(t) for t in tasks))
        if len(parts) == 1:
            parts.append("No tienes tareas para hoy.")
        hooked = [line for hook in self.summary_hooks for line in hook(now.date())]
        if extra := self._extra_lines(now) + self.extras.date_lines(now.date()) + hooked:
            parts.append("\n" + "\n".join(extra))
        habits = [habit["title"] for habit, marked, _ in self.extras.habit_status(now.date()) if not marked]
        if habits:
            parts.append("\nHábitos de hoy: " + ", ".join(habits))
        mails = self.store.open_emails(int(now.timestamp()) - MAIL_OPEN_HOURS * 3600)
        if mails:
            lines = [f"• {mail_tag(m)}{m.sender}: {m.subject}" for m in mails[:MAX_MAILS_IN_SUMMARY]]
            if len(mails) > MAX_MAILS_IN_SUMMARY:
                lines.append(f"… y {len(mails) - MAX_MAILS_IN_SUMMARY} más")
            parts.append("\nCorreos sin atender:\n" + "\n".join(lines))
        return "\n".join(parts)

    def mail_text(self, note: MailNote) -> str:
        """Aviso de un correo importante. Sin enlaces; el remitente se muestra con su dirección real."""
        from .mailwatch import clean  # Importación tardía: mailwatch no depende del asistente.

        text = f"📧 {mail_tag(note)}Correo de {note.sender}\nAsunto: {clean(note.subject, 200) or '(sin asunto)'}"
        if note.summary:
            text += f"\n{note.summary}"
        if note.task_title:
            when = f" · {self.format_due(note.task_due_at)}" if note.task_due_at is not None else ""
            text += f"\n\nTarea sugerida: {note.task_title}{when}"
        return text

    def _mail_button(self, action: str, email_id: int) -> Reply:
        note = self.store.get_email(email_id)
        if note is None:
            return Reply("Ese correo ya no está en mi lista.")
        if note.handled:
            return Reply("Ese correo ya lo habías atendido.")
        if action == "mailskip":
            self.store.mark_email(note.id, handled=True)
            return Reply("Listo, lo doy por visto.")
        if not note.task_title:
            return Reply("Ese correo no traía una tarea sugerida.")
        now = self._now()
        due_at = note.task_due_at if note.task_due_at is not None and note.task_due_at > now.timestamp() else None
        task = self.store.add_task(
            note.task_title, self._clean_category(note.task_category) or "personal", "media", due_at,
            f"correo de {note.sender}: {note.subject}", int(now.timestamp()),
        )
        self.store.mark_email(note.id, handled=True)
        self._remember_last(task)
        return self._confirmation(task, "Listo, la anoté:")

    def _with_subtasks(self, task: Task, pending: list[Task] | None = None) -> str:
        children = [t for t in pending if t.parent_id == task.id] if pending is not None else self.store.subtasks(task.id, "pending")
        lines = [self.format_task(task)] + [f"     ↳ {self.format_task(child)}" for child in children]
        return "\n".join(lines)

    def _list_text(self) -> str:
        return self._list_reply().text

    def _list_reply(self) -> Reply:
        pending = self.store.pending_tasks()
        if not pending:
            return Reply("No tienes tareas pendientes.", spoken=spoken.task_list([], {}, self._now()))
        pending_ids = {t.id for t in pending}
        roots = [t for t in pending if t.parent_id is None or t.parent_id not in pending_ids]
        steps = {root.id: [t.title for t in pending if t.parent_id == root.id] for root in roots}
        text = "Pendientes:\n" + "\n".join(self._with_subtasks(t, pending) for t in roots)
        return Reply(text, spoken=spoken.task_list(roots, steps, self._now()))

    def _confirmation(self, task: Task, prefix: str, say: str | None = None) -> Reply:
        text = f"{prefix}\n{self._with_subtasks(task)}\n\nSi algo está mal, dímelo y lo corrijo."
        return Reply(text, [[("🗑 Borrar", f"cancel:{task.id}")]], say)

    @staticmethod
    def _voice_style() -> dict[str, bool]:
        """Argumento extra para el modelo solo cuando la orden llegó por voz."""
        return {"spoken": True} if _SPOKEN.get() else {}

    # --- Validación de lo que propone el modelo ---

    def _clean_category(self, value: Any) -> str | None:
        if isinstance(value, str) and value.strip().lower() in self.config.categories:
            return value.strip().lower()
        return None

    @staticmethod
    def _clean_urgency(value: Any) -> str | None:
        return value if value in URGENCIES else None

    def _resolve_due(self, data: dict[str, Any], reference: datetime, default_time: time | None = None) -> int | None:
        """Devuelve el instante del aviso, None si no hay fecha, o lanza DueProblem.

        Todo se calcula desde `reference`, la hora en que el usuario envió el mensaje, aunque
        Hermes lo lea más tarde. Un aviso que ya venció al leerlo se envía de inmediato.
        """
        now = reference
        minutes = data.get("relative_minutes")
        if isinstance(minutes, int) and not isinstance(minutes, bool) and minutes > 0:
            return int((now + timedelta(minutes=minutes)).timestamp())

        raw_date, raw_time = data.get("date"), data.get("time")
        if not raw_date and not raw_time:
            return None
        try:
            parsed_time = datetime.strptime(raw_time, "%H:%M").time() if raw_time else None
            parsed_date = datetime.strptime(raw_date, "%Y-%m-%d").date() if raw_date else None
        except (TypeError, ValueError) as exc:
            raise DueProblem("No entendí bien la fecha.") from exc

        if parsed_date is None:
            # Solo dijo la hora: la próxima vez que llegue esa hora.
            due = datetime.combine(now.date(), parsed_time, now.tzinfo)
            if due <= now:
                due += timedelta(days=1)
            return int(due.timestamp())

        if parsed_time is None:
            due = datetime.combine(parsed_date, default_time or self.config.default_task_time, now.tzinfo)
            if parsed_date == now.date() and due <= now:
                due = now + timedelta(hours=1)
            return int(due.timestamp())

        due = datetime.combine(parsed_date, parsed_time, now.tzinfo)
        if due <= now:
            raise DueProblem(f"Esa fecha ya pasó ({self.format_due(int(due.timestamp()))}).")
        return int(due.timestamp())

    def _resolve_deadline(self, data: dict[str, Any], source: str, reference: datetime) -> int | None:
        """Hora de vencimiento pedida en el mensaje; None si no habló de un límite."""
        raw_date, raw_time = data.get("deadline_date"), data.get("deadline_time")
        if not (raw_date or raw_time) or not DEADLINE_HINT.search(source):
            return None
        try:
            return self._resolve_due({"date": raw_date, "time": raw_time}, reference, DEFAULT_DEADLINE_TIME)
        except DueProblem as exc:
            raise DueProblem(str(exc).replace("Esa fecha", "La fecha límite")) from exc

    @staticmethod
    def _only_a_limit(data: dict[str, Any], source: str) -> bool:
        return bool(
            (data.get("date") or data.get("time"))
            and not (data.get("deadline_date") or data.get("deadline_time") or data.get("relative_minutes"))
            and DEADLINE_HINT.search(source)
            and not START_HINT.search(source)
        )

    def _pending_by_id(self, value: Any) -> Task | None:
        if not isinstance(value, int) or isinstance(value, bool):
            return None
        task = self.store.get_task(value)
        return task if task and task.status == "pending" else None

    def _last_task(self) -> Task | None:
        raw = self.store.kv_get(LAST_TASK_KEY)
        return self._pending_by_id(int(raw)) if raw else None

    def _remember_last(self, task: Task) -> None:
        self.store.kv_set(LAST_TASK_KEY, str(task.id))

    # --- Acciones ---

    def _create(self, data: dict[str, Any], source: str, reference: datetime) -> Reply:
        for hook in self.create_hooks:
            if (hooked := hook(data, source, reference)) is not None:
                return hooked
        now_ts = int(self._now().timestamp())
        title = str(data.get("title") or source).strip()[:200]
        category = self._clean_category(data.get("category")) or "personal"
        urgency = self._clean_urgency(data.get("urgency")) or "media"
        problem = None
        if data.get("date") and not data.get("time") and not TIME_HINT.search(source):
            # El modelo a veces inventa la fecha de hoy cuando el mensaje no menciona ninguna.
            data = {**data, "date": None}
        try:
            due_at = self._resolve_due(data, reference)
        except DueProblem as exc:
            due_at, problem = None, str(exc)
        deadline_at = None
        if not problem:
            if self._only_a_limit(data, source):
                # "A más tardar el jueves a las 6": el modelo la puso como inicio, pero es el vencimiento.
                data = {**data, "deadline_date": data.get("date"), "deadline_time": data.get("time"), "date": None, "time": None}
                due_at = None
            try:
                deadline_at = self._resolve_deadline(data, source, reference)
            except DueProblem as exc:
                problem = str(exc)
        if deadline_at is not None and due_at is not None and deadline_at < due_at:
            if data.get("relative_minutes") or data.get("date") or data.get("time"):
                problem = "La fecha límite quedaba antes del inicio; guardé solo el inicio."
            deadline_at = None
        repeat = clean_repeat(data.get("repeat_minutes")) or repeat_in_text(source) or None
        if repeat and due_at is None and not problem:
            due_at = int(reference.timestamp())  # "Repíteme X cada hora" sin hora: empieza ya.
        task = self.store.add_task(title, category, urgency, due_at, source, now_ts, repeat, deadline_at=deadline_at)
        for step in clean_subtasks(data.get("subtasks")):
            self.store.add_task(step, category, "media", None, source, now_ts, parent_id=task.id)
        self._remember_last(task)
        if problem and task.due_at is None and task.deadline_at is None:
            return self._confirmation(task, f"Guardada sin aviso. {problem} ¿Para cuándo la dejo?")
        if problem:
            return self._confirmation(task, f"La anoté. {problem}")
        steps = [step.title for step in self.store.subtasks(task.id, "pending")]
        return self._confirmation(task, "Listo, la anoté:", spoken.created(task, self._now(), steps))

    def _edit(self, data: dict[str, Any], reference: datetime) -> Reply:
        task = self._pending_by_id(data.get("task_id")) or self._last_task()
        if task is None:
            return Reply("No sé qué tarea quieres cambiar. Revisa /tareas y dime el número.")
        changes: dict[str, Any] = {}
        if data.get("title"):
            changes["title"] = str(data["title"]).strip()[:200]
        if category := self._clean_category(data.get("category")):
            changes["category"] = category
        if urgency := self._clean_urgency(data.get("urgency")):
            changes["urgency"] = urgency
        try:
            due_at = self._resolve_due(data, reference)
        except DueProblem as exc:
            return Reply(f"No la cambié. {exc} ¿Para cuándo la dejo?")
        if due_at is not None:
            changes.update(due_at=due_at, notified_at=None)
        try:
            deadline_at = self._resolve_deadline(data, data.get("_source", ""), reference)
        except DueProblem as exc:
            return Reply(f"No la cambié. {exc}")
        if deadline_at is not None:
            start = changes.get("due_at", task.due_at)
            if start is not None and deadline_at < start:
                return Reply("No la cambié: la fecha límite quedaría antes del inicio.")
            changes.update(deadline_at=deadline_at, deadline_notified_at=None)
        repeat = clean_repeat(data.get("repeat_minutes"))
        if repeat is None:
            repeat = repeat_in_text(data.get("_source", ""))
        if repeat == 0:
            changes["repeat_minutes"] = None
        elif repeat:
            changes["repeat_minutes"] = repeat
            if task.due_at is None and "due_at" not in changes:
                changes.update(due_at=int(reference.timestamp()), notified_at=None)
        if not changes:
            return Reply("No entendí qué quieres cambiar. Por ejemplo: «ponla para el lunes a las 10».")
        updated = self.store.update_task(task.id, int(self._now().timestamp()), **changes)
        self._remember_last(updated)  # type: ignore[arg-type]
        confirmation = self._confirmation(updated, "Corregida:", spoken.edited(updated, self._now()))  # type: ignore[arg-type]
        for hook in self.edit_hooks:
            if (asked := hook(updated, changes)) is not None:  # type: ignore[arg-type]
                say = None if confirmation.spoken is None else f"{confirmation.spoken} {asked.spoken or asked.text}"
                return Reply(
                    f"{confirmation.text}\n\n{asked.text}", asked.buttons or confirmation.buttons, say, asked.awaits_answer
                )
        return confirmation

    def _closed(self, task: Task, status: str) -> None:
        """Avisa a los ganchos de que una tarea principal se cerró."""
        if task.parent_id is None and self.finish_hooks:
            closed = self.store.get_task(task.id) or task
            for hook in self.finish_hooks:
                hook(closed, status, self._now())

    def _finish(self, task_id: Any, status: str, guarded: bool = True) -> Reply:
        task = self._pending_by_id(task_id)
        if task is None:
            return Reply("No identifiqué esa tarea. Revisa /tareas y dime el número.")
        if guarded and status == "cancelled" and task.parent_id is None:
            for guard in self.cancel_guards:
                if (asked := guard(task)) is not None:
                    return asked
        now_ts = int(self._now().timestamp())
        self.store.set_status(task.id, status, now_ts)
        self._closed(task, status)
        lines = [f"{'✅ Hecho' if status == 'done' else '🗑 Cancelada'}: {task.title}"]
        children = self.store.subtasks(task.id, "pending")
        for child in children:  # Terminar o cancelar la principal arrastra a sus subtareas.
            self.store.set_status(child.id, status, now_ts)
        if children:
            verb = "completé" if status == "done" else "cancelé"
            lines.append(f"También {verb} sus {len(children)} subtareas pendientes.")
        if task.parent_id is not None and (parent := self._pending_by_id(task.parent_id)):
            if not self.store.subtasks(parent.id, "pending"):
                if any(child.status == "done" for child in self.store.subtasks(parent.id)):
                    self.store.set_status(parent.id, "done", now_ts)
                    self._closed(parent, "done")
                    lines.append(f"🎉 Con eso terminaste «{parent.title}».")
            else:
                left = len(self.store.subtasks(parent.id, "pending"))
                lines.append(f"Quedan {left} de «{parent.title}».")
        return Reply("\n".join(lines), spoken=spoken.finished(task, status, lines[1:]))

    def _add_subtasks(self, data: dict[str, Any], text: str) -> Reply:
        parent = self._pending_by_id(data.get("task_id")) or self._task_named_in(text) or self._last_task()
        if parent is None:
            return Reply("No sé a qué tarea agregar los pasos. Revisa /tareas y usa /sub con su número.")
        if parent.parent_id is not None:  # Un solo nivel: los pasos de un paso van a la principal.
            parent = self._pending_by_id(parent.parent_id) or parent
        steps = clean_subtasks(data.get("subtasks")) or clean_subtasks([data.get("title")])
        if not steps:
            return Reply("No entendí qué pasos agregar. Por ejemplo: «agrega a la mudanza: empacar libros».")
        now_ts = int(self._now().timestamp())
        for step in steps:
            self.store.add_task(step, parent.category, "media", None, text, now_ts, parent_id=parent.id)
        self._remember_last(parent)
        return self._confirmation(
            parent, f"Agregué {len(steps)} {'paso' if len(steps) == 1 else 'pasos'}:", spoken.steps_added(parent, steps)
        )

    def _remember(self, data: dict[str, Any], text: str) -> Reply:
        fact = str(data.get("title") or text).strip()[:500]
        fact_id = self.store.add_fact(fact, int(self._now().timestamp()))
        return Reply(f"🧠 Lo recordaré: {fact}", [[("🗑 Olvidar", f"forget:{fact_id}")]])

    def _web_search(self, data: dict[str, Any], text: str, reference: datetime) -> Reply:
        if self.search is None:
            return Reply("Todavía no tengo acceso a internet configurado.")
        query = str(data.get("title") or text).strip()[:300]
        upcoming_from = reference.date() if UPCOMING_HINT.search(f"{text} {query}") else None
        try:
            results = self.search.search(query, upcoming_from)
        except SearchError as exc:
            log.warning("La búsqueda falló: %s", exc)
            return Reply("No pude buscar en internet en este momento. Inténtalo otra vez en un rato.")
        if not results:
            return Reply("No encontré resultados sobre eso.")
        answer = self.llm.answer_from_web(text, query, results, reference, **self._voice_style())
        domains = dict.fromkeys(
            (urlsplit(r.url).hostname or "").removeprefix("www.") for r in results[:2]
        )
        sources = ", ".join(d for d in domains if d)
        answer = plain_text(answer)
        return Reply(f"{answer}\n\nFuente: {sources}" if sources else answer)

    # --- Cancelar varias tareas: siempre con confirmación y decidido por código ---

    def _request_bulk_cancel(self, now: datetime) -> Reply:
        pending = self.store.pending_tasks()
        if not pending:
            return Reply("No tienes tareas pendientes.")
        self.store.kv_set(
            BULK_CANCEL_KEY,
            json.dumps({"ids": [t.id for t in pending], "expires": int(now.timestamp()) + BULK_CANCEL_SECONDS}),
        )
        question = "¿Cancelo esta tarea?" if len(pending) == 1 else f"¿Cancelo estas {len(pending)} tareas?"
        listing = "\n".join(self.format_task(t) for t in pending)
        return Reply(
            f"{question}\n{listing}\n\nResponde «sí» para confirmar.",
            [[("✅ Sí, cancelar", "bulk:yes"), ("✖ No", "bulk:no")]],
        )

    def _take_bulk_cancel(self, now: datetime) -> list[int] | None:
        """Devuelve y consume la solicitud pendiente, si sigue vigente."""
        raw = self.store.kv_get(BULK_CANCEL_KEY)
        if not raw:
            return None
        self.store.kv_set(BULK_CANCEL_KEY, "")
        request = json.loads(raw)
        return request["ids"] if int(now.timestamp()) <= request["expires"] else None

    def _confirm_bulk_cancel(self, ids: list[int], now: datetime) -> Reply:
        cancelled = [task for task_id in ids if (task := self._pending_by_id(task_id))]
        for task in cancelled:
            self.store.set_status(task.id, "cancelled", int(now.timestamp()))
            self._closed(task, "cancelled")
        if not cancelled:
            return Reply("Esas tareas ya no estaban pendientes.")
        return Reply("🗑 Cancelada: " + cancelled[0].title if len(cancelled) == 1 else f"🗑 Cancelé {len(cancelled)} tareas.")

    def _bulk_cancel_flow(self, text: str, now: datetime) -> Reply | None:
        ids = self._take_bulk_cancel(now)
        plain = "".join(c for c in unicodedata.normalize("NFD", text.lower()) if unicodedata.category(c) != "Mn")
        plain = plain.strip(" ¡!¿?.,…")
        if ids is not None:
            if CONFIRM_YES.fullmatch(plain):
                return self._confirm_bulk_cancel(ids, now)
            if CONFIRM_NO.fullmatch(plain):
                return Reply("Listo, no cancelé nada.")
        return self._request_bulk_cancel(now) if BULK_CANCEL_REQUEST.search(plain) else None

    def _task_named_in(self, text: str, candidates: list[Task] | None = None) -> Task | None:
        """La tarea pendiente cuyo título comparte más palabras con el mensaje, si hay una sola."""
        words = significant_words(text)
        tasks = self.store.pending_tasks() if candidates is None else candidates
        scored = sorted(
            ((len(words & significant_words(task.title)), task) for task in tasks),
            key=lambda pair: pair[0],
            reverse=True,
        )
        if not scored or scored[0][0] == 0 or (len(scored) > 1 and scored[1][0] == scored[0][0]):
            return None
        return scored[0][1]

    def _memory_for_chat(self, text: str) -> str:
        """Reúne lo relacionado con la pregunta; el historial reciente ya va aparte."""
        facts = [fact for _, fact in self.store.search_facts(text, MEMORY_FACTS)]
        if not facts:
            facts = [fact for _, fact in self.store.list_facts(FALLBACK_FACTS)]
        parts = [f"- {fact}" for fact in facts]
        tz = self._now().tzinfo
        for ts, said in self.store.search_messages(text, MEMORY_MESSAGES, HISTORY_TURNS):
            moment = datetime.fromtimestamp(ts, tz)
            parts.append(f"- El {moment.day} {MONTHS[moment.month - 1]} el usuario dijo: {said[:200]}")
        return "\n".join(parts)

    def _dispatch(self, data: dict[str, Any], text: str, reference: datetime) -> Reply:
        intent = data["intent"]
        if intent != "create_task" and repeat_in_text(text) == 0:
            # "Ya no me repitas X" no es cancelar X: el modelo los confundía.
            task = self._pending_by_id(data.get("task_id")) or self._task_named_in(text) or self._last_task()
            if task is None:
                return Reply("No sé en qué tarea dejar de insistir. Usa /insistir con su número y 0.")
            return self._edit({"task_id": task.id, "repeat_minutes": 0}, reference)
        if intent == "create_task":
            return self._create(data, text, reference)
        if intent == "edit_task":
            return self._edit({**data, "_source": text}, reference)
        if intent == "add_subtasks":
            return self._add_subtasks(data, text)
        if intent == "remember_fact":
            return self._remember(data, text)
        if intent == "web_search":
            return self._web_search(data, text, reference)
        if intent == "complete_task":
            task_id = data.get("task_id")
            if (task := self._pending_by_id(task_id)) and (steps := self.store.subtasks(task.id, "pending")):
                # Si la frase nombra un paso, se completa ese paso y no toda la tarea con sus pasos.
                if step := self._task_named_in(text, steps):
                    task_id = step.id
            return self._finish(task_id, "done")
        if intent == "cancel_task":
            return self._finish(data.get("task_id"), "cancelled")
        if intent == "list_tasks":
            return self._list_reply()
        if (urgency := requested_urgency(text)) and (task := self._task_named_in(text)):
            # El modelo a veces toma "ponla urgente" como conversación; si nombra una tarea, se edita.
            return self._edit({"task_id": task.id, "urgency": urgency}, reference)
        if self.search is not None and LIVE_INFO_HINT.search(text):
            # El modelo a veces trata esto como conversación y contesta que no lo sabe.
            facts = "; ".join(fact for _, fact in self.store.search_facts(text, 3))
            return self._web_search({"title": f"{text} ({facts})" if facts else text}, text, reference)
        return Reply(
            plain_text(
                self.llm.reply(
                    text, self.store.recent_messages(HISTORY_TURNS), self._memory_for_chat(text), **self._voice_style()
                )
            )
        )

    def _voice_command(self, choice: str) -> Reply:
        current = describe_voice(self.store.kv_get(VOICE_KEY) or self.config.voice)
        if not choice:
            return Reply(f"Voz actual: {current}\n\n{VOICE_HELP}")
        if choice.partition(":")[0].strip().lower() not in DEFAULT_VOICES:
            return Reply(f"No conozco esa voz.\n\n{VOICE_HELP}")
        chosen = describe_voice(choice)
        self.store.kv_set(VOICE_KEY, chosen)
        return Reply(f"Listo, la próxima respuesta en casa será con la voz {chosen}. Dime «Hermes» para oírla.")

    def _command(self, text: str) -> Reply:
        command, _, argument = text.partition(" ")
        command = command.split("@")[0].lower()
        if command in ("/start", "/ayuda"):
            return Reply("Hola, soy Hermes.\n\n" + HELP_TEXT)
        if command == "/tareas":
            return self._list_reply()
        if command == "/voz":
            return self._voice_command(argument.strip())
        if command == "/hoy":
            return Reply(self.build_summary())
        if command == "/noche":
            return Reply(self.build_evening())
        if command == "/semana":
            return Reply(self.build_weekly()[0])
        if command in self.command_hooks:
            return self.command_hooks[command](argument)
        if (extra := self.extras.command(command, argument)) is not None:
            return extra
        if command in ("/hecho", "/borrar"):
            if not argument.strip().isdigit():
                return Reply(f"Dime el número de la tarea, por ejemplo: {command} 3")
            return self._finish(int(argument), "done" if command == "/hecho" else "cancelled")
        if command == "/sub":
            number, _, step = argument.strip().partition(" ")
            if not number.isdigit() or not step.strip():
                return Reply("Uso: /sub 3 empacar libros (agrega un paso a la tarea 3).")
            if self._pending_by_id(int(number)) is None:
                return Reply("No identifiqué esa tarea. Revisa /tareas y dime el número.")
            return self._add_subtasks({"task_id": int(number), "subtasks": [step]}, text)
        if command in ("/insistir", "/repetir"):  # «/repetir» queda como alias
            parts = argument.split()
            if len(parts) != 2 or not all(p.isdigit() for p in parts):
                return Reply("Uso: /insistir 3 30 (tarea 3, cada 30 minutos). Con 0 dejo de insistir.")
            if self._pending_by_id(int(parts[0])) is None:
                return Reply("No identifiqué esa tarea. Revisa /tareas y dime el número.")
            return self._edit({"task_id": int(parts[0]), "repeat_minutes": int(parts[1])}, self._now())
        if command == "/urgente":
            if not argument.strip().isdigit():
                return Reply("Dime el número de la tarea, por ejemplo: /urgente 3")
            if self._pending_by_id(int(argument)) is None:
                return Reply("No identifiqué esa tarea. Revisa /tareas y dime el número.")
            return self._edit({"task_id": int(argument), "urgency": "alta"}, self._now())
        if command == "/memoria":
            facts = self.store.list_facts()
            if not facts:
                return Reply("Todavía no me has contado datos para recordar.")
            return Reply("Lo que recuerdo:\n" + "\n".join(f"#{i} {fact}" for i, fact in facts))
        if command == "/olvidar":
            if not argument.strip().isdigit():
                return Reply("Dime el número del dato, por ejemplo: /olvidar 2. Los ves con /memoria.")
            return Reply("Listo, lo olvidé." if self.store.delete_fact(int(argument)) else "No encontré ese dato.")
        return Reply("No conozco ese comando.\n\n" + HELP_TEXT)

    # --- Entradas ---

    def handle_text(
        self, text: str, sent_at: datetime | None = None, spoken: bool = False, channel: str = "telegram"
    ) -> Reply:
        """Con spoken=True la orden llegó por voz: la respuesta trae una versión para decir en voz alta.

        `channel` dice por dónde llegó (telegram, page o home); los ganchos lo leen en `self.channel`.
        """
        token = _SPOKEN.set(spoken)
        channel_token = _CHANNEL.set(channel)
        try:
            return self._handle_text(text, sent_at)
        finally:
            _CHANNEL.reset(channel_token)
            _SPOKEN.reset(token)

    def _handle_text(self, text: str, sent_at: datetime | None) -> Reply:
        text = text.strip()
        now = self._now()
        reference = min(sent_at, now) if sent_at else now
        now_ts = int(reference.timestamp())
        note = ""
        for hook in self.answer_hooks:
            if (answered := hook(text, reference)) is not None:
                if not isinstance(answered, str):
                    self.store.log_message("user", text, now_ts)
                    self.store.log_message("hermes", answered.text, int(self._now().timestamp()))
                    return answered
                note = answered  # No era la respuesta: se antepone esta nota a la orden normal.
                break
        if text.startswith("/"):
            reply = self._command(text)
        elif (extra := self.extras.handle(text, reference)) is not None:
            reply = extra
        elif (hooked := next((r for hook in self.text_hooks if (r := hook(text, reference)) is not None), None)) is not None:
            reply = hooked
        elif (bulk := self._bulk_cancel_flow(text, now)) is not None:
            reply = bulk
        else:
            try:
                pending = self.store.pending_tasks()
                facts = [fact for _, fact in self.store.search_facts(text, MEMORY_FACTS)]
                data = self.llm.interpret(
                    text, reference, pending, self._last_task(), self.config.categories, facts
                )
                reply = self._dispatch(data, text, reference)
            except LLMError as exc:
                log.warning("El modelo falló: %s", exc)
                task = self.store.add_task(text[:200], "personal", "media", None, text, now_ts)
                self._remember_last(task)
                reply = Reply(
                    f"El modelo no respondió, así que lo guardé tal cual para no perderlo (#{task.id}, sin fecha)."
                )
        if note:
            reply = dataclasses.replace(reply, text=f"{note}\n\n{reply.text}")
        self.store.log_message("user", text, now_ts)
        self.store.log_message("hermes", reply.text, int(self._now().timestamp()))
        return reply

    def handle_button(self, data: str) -> Reply:
        if data in ("bulk:yes", "bulk:no"):
            now = self._now()
            ids = self._take_bulk_cancel(now)
            if ids is None:
                return Reply("Esa solicitud ya venció. Pídemelo otra vez si quieres.")
            return self._confirm_bulk_cancel(ids, now) if data == "bulk:yes" else Reply("Listo, no cancelé nada.")
        action, _, raw_id = data.partition(":")
        if not raw_id.isdigit():
            return Reply("No entendí ese botón.")
        if action in ("mailtask", "mailskip"):
            return self._mail_button(action, int(raw_id))
        if action == "forget":
            return Reply("Listo, lo olvidé." if self.store.delete_fact(int(raw_id)) else "Ese dato ya no estaba.")
        if action in self.button_hooks:
            return self.button_hooks[action](int(raw_id))
        if (extra := self.extras.button(action, int(raw_id))) is not None:
            return extra
        task = self._pending_by_id(int(raw_id))
        if task is None:
            return Reply("Esa tarea ya no está pendiente.")
        now = self._now()
        now_ts = int(now.timestamp())
        if action == "done":
            return self._finish(task.id, "done")
        if action == "cancel":
            return self._finish(task.id, "cancelled")
        if action == "snooze":
            due = now + timedelta(hours=1)
        elif action == "tomorrow":
            due = datetime.combine(now.date() + timedelta(days=1), self.config.default_task_time, now.tzinfo)
        elif action == "monday":
            days = (7 - now.weekday()) % 7 or 7  # El próximo lunes; si hoy es lunes, el de la otra semana.
            due = datetime.combine(now.date() + timedelta(days=days), self.config.default_task_time, now.tzinfo)
        elif action == "wait3":
            due = datetime.combine(now.date() + timedelta(days=3), self.config.default_task_time, now.tzinfo)
        else:
            return Reply("No entendí ese botón.")
        self.store.update_task(task.id, now_ts, due_at=int(due.timestamp()), notified_at=None)
        return Reply(f"Pospuesta para {self.format_due(int(due.timestamp()))}: {task.title}")
