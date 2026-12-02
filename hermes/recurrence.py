"""Lógica pura de las tareas recurrentes: fechas de una serie y ciclo de vida de sus copias.

Sin base de datos, sin red y sin reloj propio: recibe `today` y las horas que necesite. Las fechas
son `date` y las horas `time`. Incluye también los textos de la serie y la interpretación local y
determinista de frases y del formulario.
"""
from __future__ import annotations

import re
import unicodedata
from calendar import monthrange
from dataclasses import dataclass, replace
from datetime import date, datetime, time, timedelta, tzinfo

# Intervalos admitidos (RF-9): (mínimo, máximo) de N días, semanas o meses.
LIMITS = {"days": (1, 365), "weeks": (1, 52), "weekdays": (1, 52), "monthday": (1, 12)}
# Fecha límite relativa admitida (RF-11): días después de aparecer.
DEADLINE_DAYS = (0, 30)


@dataclass(frozen=True)
class Rule:
    """La regla de periodicidad de una serie."""

    kind: str                  # days | weeks | weekdays | monthday
    every: int                 # N: días, semanas o meses
    weekdays: tuple[int, ...]  # solo en weekdays (lunes = 0)
    month_day: int | None      # solo en monthday (1 a 31)
    mode: str                  # completion | fixed
    anchor: date               # referencia de RF-28 (primera copia) o de RF-43 (edición)


def _monday(day: date) -> date:
    return day - timedelta(days=day.weekday())


def _add_months(first_of_month: date, months: int, wanted_day: int) -> date:
    """El `wanted_day` del mes que queda `months` meses después; en los meses cortos, el último día."""
    total = first_of_month.month - 1 + months
    year, month = first_of_month.year + total // 12, total % 12 + 1
    return date(year, month, min(wanted_day, monthrange(year, month)[1]))


def _month_index(day: date, anchor: date) -> int:
    return (day.year - anchor.year) * 12 + day.month - anchor.month


def _step_days(rule: Rule) -> int:
    return rule.every * (7 if rule.kind == "weeks" else 1)


def _uses_completion(rule: Rule) -> bool:
    """Solo días y semanas admiten «desde que se completa»; los demás van siempre en fecha fija."""
    return rule.mode == "completion" and rule.kind in ("days", "weeks")


# --- Fechas de la serie (RF-20, RF-27, RF-28) -------------------------------------------------

def is_date(rule: Rule, day: date) -> bool:
    """Si `day` es una fecha de la serie según su referencia."""
    if rule.kind in ("days", "weeks"):
        delta = (day - rule.anchor).days
        return delta >= 0 and delta % _step_days(rule) == 0
    if rule.kind == "weekdays":
        if day.weekday() not in rule.weekdays or day < _monday(rule.anchor):
            return False
        return ((_monday(day) - _monday(rule.anchor)).days // 7) % rule.every == 0
    if rule.kind == "monthday":
        diff = _month_index(day, rule.anchor)
        wanted = rule.month_day or rule.anchor.day
        return diff >= 0 and diff % rule.every == 0 and day.day == min(wanted, monthrange(day.year, day.month)[1])
    return False


def next_date(rule: Rule, since: date, inclusive: bool) -> date:
    """La primera fecha de la serie desde `since` (incluido o no)."""
    start = since if inclusive else since + timedelta(days=1)
    if rule.kind in ("days", "weeks"):
        if start <= rule.anchor:
            return rule.anchor
        step = _step_days(rule)
        return rule.anchor + timedelta(days=-(-(start - rule.anchor).days // step) * step)
    if rule.kind == "weekdays":
        day = max(start, _monday(rule.anchor))
        for _ in range(7 * rule.every + 14):
            if is_date(rule, day):
                return day
            day += timedelta(days=1)
        raise ValueError("La regla de días de la semana no tiene fechas")
    first = rule.anchor.replace(day=1)
    wanted = rule.month_day or rule.anchor.day
    diff = max(_month_index(start, first), 0)
    months = -(-diff // rule.every) * rule.every
    while True:
        candidate = _add_months(first, months, wanted)
        if candidate >= start:
            return candidate
        months += rule.every


def last_between(rule: Rule, start: date, end: date) -> date | None:
    """La fecha de la serie más reciente dentro de [start, end] (RF-27), o None."""
    if end < start:
        return None
    if rule.kind in ("days", "weeks"):
        if end < rule.anchor:
            return None
        step = _step_days(rule)
        found = rule.anchor + timedelta(days=((end - rule.anchor).days // step) * step)
        return found if found >= start else None
    day = end
    while day >= start:
        if is_date(rule, day):
            return day
        day -= timedelta(days=1)
    return None


# --- Ciclo de vida (RF-17, RF-22, RF-23, RF-27, RF-34, RF-43, RF-45, RF-70) -------------------

def first_appearance(rule: Rule, today: date) -> tuple[date, date]:
    """(referencia, fecha) de la primera copia al crear la serie o al editar una sin copias (RF-17, RF-28)."""
    if rule.kind in ("days", "weeks"):
        return today, today
    if rule.kind == "weekdays":
        # La primera copia es el primer día elegido desde hoy; las semanas se cuentan desde la suya.
        scan = replace(rule, every=1, anchor=_monday(today))
        first = next_date(scan, today, True)
        return _monday(first), first
    wanted = rule.month_day or today.day
    scan = replace(rule, every=1, month_day=wanted, anchor=today.replace(day=1))
    first = next_date(scan, today, True)
    return first.replace(day=1), first


def after_close(rule: Rule, closed_on: date) -> date:
    """Cuándo aparece la siguiente copia al completar (o cancelar «Solo esta vez») el día `closed_on`."""
    if _uses_completion(rule):
        return closed_on + timedelta(days=_step_days(rule))
    return next_date(rule, closed_on, False)


def pending_appearance(rule: Rule, next_on: date | None, today: date, has_active: bool,
                       paused: bool, enabled: bool) -> date | None:
    """La fecha con la que debe aparecer ahora una copia, o None (RF-20, RF-21, RF-27, RF-44, RF-50)."""
    if paused or not enabled or has_active or next_on is None or next_on > today:
        return None
    if _uses_completion(rule):
        return next_on
    return last_between(rule, next_on, today) or next_on


def on_resume(rule: Rule, next_on: date | None, today: date, has_active: bool) -> date | None:
    """La próxima aparición al reanudar la serie o al volver a encender el interruptor (RF-45)."""
    if _uses_completion(rule):
        return max(next_on, today) if next_on is not None else None
    if has_active:
        return next_on
    return next_date(rule, today, True)


def on_edit(rule: Rule, last_copy_on: date | None, last_closed_on: date | None, has_active: bool,
            had_copies: bool, today: date) -> tuple[date, date | None]:
    """(referencia, próxima aparición) tras cambiar el intervalo o el modo (RF-43, RF-70).

    `rule` es la regla nueva; su `anchor` se ignora. Si la fecha recalculada ya pasó, la copia
    aparece hoy (RF-70).
    """
    if not had_copies or last_copy_on is None:
        anchor, first = first_appearance(rule, today)
        return anchor, first
    if _uses_completion(rule):
        anchor = last_copy_on
        next_on = None if has_active else (last_closed_on or last_copy_on) + timedelta(days=_step_days(rule))
    else:
        if rule.kind == "weekdays":
            anchor = _monday(last_copy_on)
        elif rule.kind == "monthday":
            anchor = last_copy_on.replace(day=1)
        else:
            anchor = last_copy_on
        next_on = None if has_active else next_date(replace(rule, anchor=anchor), last_copy_on, False)
    if next_on is not None and next_on < today:
        next_on = today
    return anchor, next_on


def upcoming(rule: Rule, today: date) -> date:
    """La próxima fecha de la serie después de hoy: el «vuelve el…» con copia activa (RF-42)."""
    return next_date(rule, today, False)


# --- Instantes de una copia (RF-18, RF-19, RF-32) ---------------------------------------------

def instants(day: date, remind_at: time | None, deadline_days: int | None,
             tz: tzinfo | None) -> tuple[int, bool, int | None]:
    """(inicio, solo_el_día, vencimiento) de una copia como marcas de tiempo.

    Sin hora de aviso, la copia lleva solo el día (a las 00:00) y no cuenta como vencida hasta el
    final de su día. La fecha límite relativa vence a las 23:59 del día límite.
    """
    due = datetime.combine(day, remind_at or time(0, 0), tz)
    deadline = None
    if deadline_days is not None:
        deadline = int(datetime.combine(day + timedelta(days=deadline_days), time(23, 59), tz).timestamp())
    return int(due.timestamp()), remind_at is None, deadline


def insist_start(day: date, summary_time: time, created_at: datetime, tz: tzinfo | None) -> datetime:
    """Cuándo empieza a insistir una copia sin hora: a la hora del resumen o desde que aparece si es más tarde."""
    return max(datetime.combine(day, summary_time, tz), created_at)


# --- Textos (RF-9, RF-10, RF-42) --------------------------------------------------------------

_DAY_NAMES = ("lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo")
_DAY_SHORT = ("lun", "mar", "mié", "jue", "vie", "sáb", "dom")
_MONTH_SHORT = ("ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic")


def short_day(day: date) -> str:
    """«jue 12 nov»."""
    return f"{_DAY_SHORT[day.weekday()]} {day.day} {_MONTH_SHORT[day.month - 1]}"


def _join(names: list[str]) -> str:
    return names[0] if len(names) == 1 else ", ".join(names[:-1]) + " y " + names[-1]


def interval_text(rule: Rule) -> str:
    """El intervalo legible: «cada 5 días», «lunes y jueves», «el 15 cada 3 meses»."""
    if rule.kind == "days":
        return "cada día" if rule.every == 1 else f"cada {rule.every} días"
    if rule.kind == "weeks":
        return "cada semana" if rule.every == 1 else f"cada {rule.every} semanas"
    if rule.kind == "weekdays":
        days = tuple(sorted(set(rule.weekdays)))
        if rule.every == 1:
            if days == (0, 1, 2, 3, 4):
                return "de lunes a viernes"
            if days == tuple(range(7)):
                return "todos los días"
            if len(days) == 1:
                return f"cada {_DAY_NAMES[days[0]]}"
            return _join([_DAY_NAMES[d] for d in days])
        return f"{_join([_DAY_NAMES[d] for d in days])} cada {rule.every} semanas"
    day = rule.month_day or rule.anchor.day
    return f"el {day} de cada mes" if rule.every == 1 else f"el {day} cada {rule.every} meses"


def mode_text(rule: Rule) -> str:
    return "desde que se completa" if _uses_completion(rule) else "fecha fija"


def state_text(rule: Rule, paused: bool, next_on: date | None, active_on: date | None, today: date) -> str:
    """El estado de la fila de una serie (RF-42)."""
    if paused:
        return "En pausa"
    if active_on is None:
        return f"Vuelve el {short_day(next_on)}" if next_on else ""
    if _uses_completion(rule):
        if rule.kind == "weeks":
            unit = "semana" if rule.every == 1 else "semanas"
        else:
            unit = "día" if rule.every == 1 else "días"
        return f"Activa desde {short_day(active_on)} · vuelve {rule.every} {unit} después de completarla"
    return f"Activa desde {short_day(active_on)} · vuelve el {short_day(upcoming(rule, today))}"


# --- Frases (RF-8 a RF-12, RF-16, RF-63, RF-64, RF-65) ----------------------------------------

@dataclass(frozen=True)
class Parsed:
    """La periodicidad que dice una frase. `span` es el tramo de la frase que la expresa."""

    kind: str
    every: int
    weekdays: tuple[int, ...]
    month_day: int | None
    mode: str
    deadline_days: int | None
    span: tuple[int, int]


@dataclass(frozen=True)
class AskDays:
    """«Dos veces por semana» sin días: hay que preguntar cuáles (RF-64)."""

    span: tuple[int, int]


@dataclass(frozen=True)
class RuleProblem:
    """Periodicidad o fecha límite fuera de lo admitido: no se crea nada (RF-16)."""

    text: str
    field: str = "interval"


class FormError(ValueError):
    """Dato inválido del formulario de la serie; `field` dice cuál (RF-59)."""

    def __init__(self, field: str, message: str) -> None:
        super().__init__(message)
        self.field = field


_INTERVAL_PROBLEM = (
    "No creé nada: esa periodicidad no la manejo. Puedo hacer recurrentes cada 1 a 365 días, cada 1 a 52 "
    "semanas, ciertos días de la semana (también cada 2 o más semanas) o un día del mes cada 1 a 12 meses. "
    "Por ejemplo: «cada lunes sacar la basura»."
)
_DEADLINE_PROBLEM = (
    "No creé nada: la fecha límite puede ser de 0 a 30 días después de aparecer. "
    "Por ejemplo: «vence 2 días después»."
)

_NUMBERS = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
            "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "trece": 13, "catorce": 14,
            "quince": 15, "veinte": 20, "treinta": 30}
_N = r"(\d+|" + "|".join(sorted(_NUMBERS, key=len, reverse=True)) + r")"
_DAY = r"(?:lunes|martes|miercoles|jueves|viernes|sabados?|domingos?)"
_SEP = r"(?:\s*,\s*(?:y\s+|e\s+)?|\s+y\s+|\s+e\s+)"
_DAYLIST = rf"{_DAY}(?:{_SEP}{_DAY})*"
_RANGE = re.compile(rf"\bde\s+({_DAY})\s+a\s+({_DAY})\b")
_BETWEEN = re.compile(r"\bentre\s+semana\b")
_WEEKEND = re.compile(r"\b(?:los\s+|cada\s+|todos\s+los\s+)?fines?\s+de\s+semana\b")
_DAY_WORD = re.compile(rf"\b{_DAY}\b")

_TWICE = re.compile(r"\b(?:dos|2)\s+veces\s+(?:por|a\s+la|cada)\s+semana\b")
_MONTH_A = re.compile(rf"\bel\s+(?:dia\s+)?(\d{{1,3}})\s+(?:de\s+)?cada\s+(?:{_N}\s+)?mes(?:es)?\b")
_MONTH_B = re.compile(rf"\bcada\s+(?:{_N}\s+)?mes(?:es)?\s+el\s+(?:dia\s+)?(\d{{1,3}})\b")
_WEEKS_DAYS = re.compile(rf"\bcada\s+(?:{_N}\s+)?semanas?\s+(?:los\s+|el\s+)?({_DAYLIST})\b")
_DAYS_WEEKS = re.compile(rf"\b({_DAYLIST})\s+cada\s+(?:{_N}\s+)?semanas?\b")
_BY_HALF = re.compile(rf"\b({_DAY})\s+por\s+medio\b")
_CUE_DAYS = re.compile(rf"\b(?:cada|todos\s+los|todas\s+las|los)\s+({_DAYLIST})\b")
_GENERIC = re.compile(rf"\b(?:cada|todos\s+los|todas\s+las)\s+(?:{_N}\s+)?(dias?|semanas?|meses|mes|quincenas?|anos?)\b")

_MODE_FIXED = re.compile(r"\b(?:aunque\s+se\s+me\s+pase|fecha\s+fija)\b")
_DEADLINE = re.compile(rf"\bvence\s+(?:(el\s+mismo\s+dia)|{_N}\s+dias?\s+despues(?:\s+de\s+aparecer)?)")


def _plain(text: str) -> str:
    """Minúsculas y sin tildes, conservando el largo (para que los tramos valgan en el texto original)."""
    out = []
    for char in text:
        base = "".join(c for c in unicodedata.normalize("NFD", char.lower()) if unicodedata.category(c) != "Mn")
        out.append(base if len(base) == 1 else char.lower() if len(char.lower()) == 1 else " ")
    return "".join(out)


def _number(word: str | None) -> int | None:
    if word is None:
        return None
    return int(word) if word.isdigit() else _NUMBERS[word]


def _day_index(word: str) -> int:
    return ("lun", "mar", "mie", "jue", "vie", "sab", "dom").index(word[:3])


def _range_days(first: int, last: int) -> list[int]:
    return list(range(first, last + 1)) if first <= last else list(range(first, 7)) + list(range(0, last + 1))


def _blank_out(match: re.Match) -> str:
    return " " * len(match.group(0))


def _scan_days(plain: str) -> tuple[tuple[int, ...], str]:
    """Los días de la semana nombrados (rangos, «entre semana», fines de semana y sueltos) y el resto del texto."""
    found: set[int] = set()
    rest = plain
    for match in _RANGE.finditer(rest):
        found.update(_range_days(_day_index(match.group(1)), _day_index(match.group(2))))
    rest = _RANGE.sub(_blank_out, rest)
    if _BETWEEN.search(rest):
        found.update(range(5))
        rest = _BETWEEN.sub(_blank_out, rest)
    if _WEEKEND.search(rest):
        found.update((5, 6))
        rest = _WEEKEND.sub(_blank_out, rest)
    for match in _DAY_WORD.finditer(rest):
        found.add(_day_index(match.group(0)))
    rest = _DAY_WORD.sub(_blank_out, rest)
    return tuple(sorted(found)), rest


def _one_if_none(count: int | None) -> int:
    """1 solo si no se dijo número; un 0 explícito se queda en 0 y se rechaza por los límites."""
    return 1 if count is None else count


def _out_of_limits(kind: str, every: int, month_day: int | None) -> bool:
    low, high = LIMITS[kind]
    if not low <= every <= high:
        return True
    return month_day is not None and not 1 <= month_day <= 31


def _find_periodicity(plain: str) -> tuple[str, int, tuple[int, ...], int | None, tuple[int, int]] | AskDays | None:
    """(tipo, N, días, día del mes, tramo) de la primera periodicidad de días o más, o None."""
    match = _TWICE.search(plain)
    if match:
        days, _ = _scan_days(plain)
        if days:
            return "weekdays", 1, days, None, match.span()
        return AskDays(match.span())
    match = _MONTH_A.search(plain)
    if match:
        return "monthday", _one_if_none(_number(match.group(2))), (), int(match.group(1)), match.span()
    match = _MONTH_B.search(plain)
    if match:
        return "monthday", _one_if_none(_number(match.group(1))), (), int(match.group(2)), match.span()
    match = _WEEKS_DAYS.search(plain)
    if match:
        return "weekdays", _one_if_none(_number(match.group(1))), _scan_days(match.group(2))[0], None, match.span()
    match = _DAYS_WEEKS.search(plain)
    if match:
        return "weekdays", _one_if_none(_number(match.group(2))), _scan_days(match.group(1))[0], None, match.span()
    match = _BY_HALF.search(plain)
    if match:
        return "weekdays", 2, (_day_index(match.group(1)),), None, match.span()
    for pattern in (_RANGE, _BETWEEN, _WEEKEND):
        match = pattern.search(plain)
        if match:
            return "weekdays", 1, _scan_days(match.group(0))[0], None, match.span()
    match = _CUE_DAYS.search(plain)
    if match:
        return "weekdays", 1, _scan_days(match.group(1))[0], None, match.span()
    match = _GENERIC.search(plain)
    if match:
        count = _number(match.group(1))
        count = 1 if count is None else count
        unit = match.group(2)
        if unit.startswith("dia"):
            return "days", count, (), None, match.span()
        if unit.startswith("semana"):
            return "weeks", count, (), None, match.span()
        if unit.startswith("quincena"):
            return "weeks", 2 * count, (), None, match.span()
        if unit.startswith("ano"):
            return "monthday", 12 * count, (), None, match.span()
        return "monthday", count, (), None, match.span()
    return None


def parse(text: str) -> Parsed | AskDays | RuleProblem | None:
    """La periodicidad de una frase (RF-8 a RF-12, RF-16, RF-63, RF-64).

    None si no hay periodicidad de días o más (solo minutos u horas es Insistir, RF-12).
    """
    plain = _plain(text)
    found = _find_periodicity(plain)
    if found is None:
        return None
    if isinstance(found, AskDays):
        return found
    kind, every, weekdays, month_day, span = found
    if _out_of_limits(kind, every, month_day) or (kind == "weekdays" and not weekdays):
        return RuleProblem(_INTERVAL_PROBLEM)
    deadline = None
    match = _DEADLINE.search(plain)
    if match:
        deadline = 0 if match.group(1) else _number(match.group(2))
        if deadline is None or not DEADLINE_DAYS[0] <= deadline <= DEADLINE_DAYS[1]:
            return RuleProblem(_DEADLINE_PROBLEM, "deadline_days")
    if kind in ("days", "weeks"):
        mode = "fixed" if _MODE_FIXED.search(plain) else "completion"
    else:
        mode = "fixed"
    return Parsed(kind, every, weekdays, month_day, mode, deadline, span)


_CANCEL_ANSWERS = {
    "once": re.compile(r"\besta\s+vez\b|\bsolo\s+esta\b|\buna\s+vez\b"),
    "forever": re.compile(r"\bpara\s+siempre\b|\bsiempre\b|\btoda\s+la\s+serie\b|\bya\s+no\b"),
}
_EDIT_ANSWERS = {
    "once": re.compile(r"\besta\s+vez\b|\bsolo\s+esta\b"),
    "forward": re.compile(r"\blas\s+proximas\b|\btodas\b"),
}
_ANSWER_FILLERS = {"y", "e", "los", "las", "el", "la", "cada", "todos", "todas", "dias", "dia", "de", "a", "por",
                   "favor", "pues", "que", "sean", "seria", "serian", "mejor", "ok", "vale"}


def answer_kind(text: str, kind: str) -> str | None:
    """Qué contesta el usuario a una pregunta de cancelar («cancel») o editar («edit») una copia (RF-65).

    Da «once», «forever» o «forward»; None con cualquier otra frase o si dice las dos cosas.
    """
    options = {"cancel": _CANCEL_ANSWERS, "edit": _EDIT_ANSWERS}.get(kind)
    if options is None:
        return None
    plain = _plain(text)
    hits = [name for name, pattern in options.items() if pattern.search(plain)]
    return hits[0] if len(hits) == 1 else None


def days_answer(text: str) -> tuple[int, ...] | None:
    """Los días de la semana que contesta el usuario («martes y viernes»), o None si no es solo eso (RF-64)."""
    days, rest = _scan_days(_plain(text))
    if not days:
        return None
    return days if all(word in _ANSWER_FILLERS for word in re.findall(r"\w+", rest)) else None


# --- Formulario de la serie (RF-58, RF-59) ----------------------------------------------------

MAX_STEPS = 15
_REPEAT_RANGE = (5, 24 * 60)
_UNITS = {"days": "días", "weeks": "semanas", "weekdays": "semanas", "monthday": "meses"}


@dataclass(frozen=True)
class FormRule:
    """Los datos validados del formulario de la serie."""

    title: str
    category: str
    urgency: str
    steps: tuple[str, ...]
    kind: str
    every: int
    weekdays: tuple[int, ...]
    month_day: int | None
    mode: str
    remind_at: time | None
    deadline_days: int | None
    repeat_minutes: int | None


def _blank(value: object) -> bool:
    return value is None or (isinstance(value, str) and not value.strip())


def _whole(value: object, field: str, message: str) -> int:
    if isinstance(value, bool):
        raise FormError(field, message)
    if isinstance(value, int):
        return value
    if isinstance(value, float) and value.is_integer():
        return int(value)
    if isinstance(value, str) and re.fullmatch(r"\s*-?\d+\s*", value):
        return int(value)
    raise FormError(field, message)


def rule_from_form(payload: dict) -> FormRule:
    """Valida el formulario; `FormError(field)` con lo que falta o el rango admitido."""
    title = payload.get("title")
    title = title.strip() if isinstance(title, str) else ""
    if not title:
        raise FormError("title", "Escribe el título de la serie.")
    kind = payload.get("kind")
    if kind not in LIMITS:
        raise FormError("kind", "Elige cada cuánto se repite.")
    low, high = LIMITS[kind]
    range_text = f"Elige de {low} a {high} {_UNITS[kind]}."
    if _blank(payload.get("every")):
        raise FormError("every", range_text)
    every = _whole(payload.get("every"), "every", range_text)
    if not low <= every <= high:
        raise FormError("every", range_text)
    weekdays: tuple[int, ...] = ()
    month_day = None
    if kind == "weekdays":
        raw = payload.get("weekdays")
        days: set[int] = set()
        for item in raw if isinstance(raw, (list, tuple)) else []:
            day = _whole(item, "weekdays", "Marca días de la semana válidos.")
            if not 0 <= day <= 6:
                raise FormError("weekdays", "Marca días de la semana válidos.")
            days.add(day)
        if not days:
            raise FormError("weekdays", "Marca al menos un día de la semana.")
        weekdays = tuple(sorted(days))
    elif kind == "monthday":
        message = "Elige el día del mes, del 1 al 31."
        if _blank(payload.get("month_day")):
            raise FormError("month_day", message)
        month_day = _whole(payload.get("month_day"), "month_day", message)
        if not 1 <= month_day <= 31:
            raise FormError("month_day", message)
    mode = payload.get("mode")
    if _blank(mode):
        mode = "completion" if kind in ("days", "weeks") else "fixed"
    elif mode not in ("completion", "fixed"):
        raise FormError("mode", "Elige cómo se calcula la siguiente.")
    elif mode == "completion" and kind not in ("days", "weeks"):
        raise FormError("mode", "Estos intervalos van siempre en fecha fija.")
    urgency = payload.get("urgency")
    if _blank(urgency):
        urgency = "media"
    elif urgency not in ("baja", "media", "alta"):
        raise FormError("urgency", "Elige la urgencia: baja, normal o urgente.")
    remind_at = None
    if not _blank(payload.get("remind_at")):
        match = re.fullmatch(r"\s*(\d{1,2}):(\d{2})\s*", str(payload["remind_at"]))
        if not match or int(match.group(1)) > 23 or int(match.group(2)) > 59:
            raise FormError("remind_at", "La hora debe tener el formato HH:MM.")
        remind_at = time(int(match.group(1)), int(match.group(2)))
    deadline = None
    if not _blank(payload.get("deadline_days")):
        message = f"La fecha límite va de {DEADLINE_DAYS[0]} a {DEADLINE_DAYS[1]} días después de aparecer."
        deadline = _whole(payload["deadline_days"], "deadline_days", message)
        if not DEADLINE_DAYS[0] <= deadline <= DEADLINE_DAYS[1]:
            raise FormError("deadline_days", message)
    repeat = None
    if not _blank(payload.get("repeat_minutes")):
        minutes = _whole(payload["repeat_minutes"], "repeat_minutes", "Elige cada cuánto insistir.")
        if minutes > 0:
            repeat = min(max(minutes, _REPEAT_RANGE[0]), _REPEAT_RANGE[1])
    raw_steps = payload.get("steps")
    if raw_steps is not None and not isinstance(raw_steps, (list, tuple)):
        raise FormError("steps", "Los pasos deben ser una lista.")
    steps = tuple(str(step).strip() for step in raw_steps or [] if str(step).strip())
    if len(steps) > MAX_STEPS:
        raise FormError("steps", f"Máximo {MAX_STEPS} pasos.")
    category = payload.get("category")
    category = category.strip() if isinstance(category, str) else ""
    return FormRule(title, category or "personal", urgency, steps, kind, every, weekdays, month_day, mode,
                    remind_at, deadline, repeat)
