"""Mide qué tan bien interpreta el modelo real frases en español.

Uso: python evals/eval_intents.py [url_de_ollama] [modelo]
     python evals/eval_intents.py --sin-modelo   (solo la ruta que se decide por código)
"""
from __future__ import annotations

import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hermes import recurrence  # noqa: E402
from hermes.assistant import repeat_in_text  # noqa: E402
from hermes.bills import Bills  # noqa: E402
from hermes.config import DEFAULT_CATEGORIES  # noqa: E402
from hermes.extras import Extras  # noqa: E402
from hermes.llm import LLMError, OllamaClient  # noqa: E402
from hermes.store import Store, Task  # noqa: E402

NOW = datetime(2026, 11, 10, 18, 30).astimezone()  # martes
PENDING = [
    Task(4, "Pagar la luz", "finanzas", "media", None, "pending", None),
    Task(7, "Llamar al contador", "negocios", "media", None, "pending", None),
    Task(9, "Limpiar terrario", "reptiles", "baja", None, "pending", None),
]
LAST = PENDING[1]


def day(offset: int) -> str:
    return (NOW.date() + timedelta(days=offset)).isoformat()


# (frase, campos esperados)
CASES = [
    ("recuérdame pagar el internet mañana a las 10 de la mañana", dict(intent="create_task", date=day(1), time="10:00", category="finanzas")),
    ("tengo que llamar al cliente el viernes a las 3 de la tarde", dict(intent="create_task", date=day(3), time="15:00")),
    ("el lunes a las 8 reunión con el equipo de trabajo", dict(intent="create_task", date=day(6), time="08:00", category="trabajo")),
    ("en 45 minutos apagar el horno", dict(intent="create_task", relative_minutes=45, category="casa")),
    ("en dos horas tomar la medicina", dict(intent="create_task", relative_minutes=120)),
    ("comprar grillos para los geckos", dict(intent="create_task", date=None, time=None, category="reptiles")),
    ("urgente: entregar la declaración de impuestos pasado mañana a las 5 de la tarde", dict(intent="create_task", date=day(2), time="17:00", urgency="alta")),
    ("recuérdame cuando puedas revisar lo del jardín, no corre prisa", dict(intent="create_task", urgency="baja", category="casa")),
    ("a las 9 de la noche sacar la basura", dict(intent="create_task", time="21:00", category="casa")),
    ("mañana cita con el dentista a las 4 pm", dict(intent="create_task", date=day(1), time="16:00", category="salud")),
    ("mejor ponlo en casa", dict(intent="edit_task", category="casa", date=None, time=None)),
    ("cámbialo para el jueves a las 11", dict(intent="edit_task", date=day(2), time="11:00")),
    ("no es urgente, bájale la prioridad", dict(intent="edit_task", urgency="baja")),
    ("ya pagué la luz", dict(intent="complete_task", task_id=4)),
    ("listo lo del contador", dict(intent="complete_task", task_id=7)),
    ("borra lo de limpiar el terrario", dict(intent="cancel_task", task_id=9)),
    ("qué tareas tengo", dict(intent="list_tasks")),
    ("cuáles son mis pendientes", dict(intent="list_tasks")),
    ("hola hermes, cómo estás", dict(intent="chat")),
    ("cuál es la capital de Francia", dict(intent="chat")),
    ("mi contador se llama Luis Pérez", dict(intent="remember_fact")),
    ("mi gecko se llama Rocky y come grillos", dict(intent="remember_fact")),
    ("cómo se llama mi contador", dict(intent="chat")),
    ("qué come mi gecko", dict(intent="chat")),
    ("recuérdame llamar a Luis mañana a las 9", dict(intent="create_task", date=day(1), time="09:00")),
    ("empiezo el reporte mañana a las 9 y vence el viernes a las 5 de la tarde",
     dict(intent="create_task", date=day(1), time="09:00", deadline_date=day(3), deadline_time="17:00")),
    ("tengo que entregar el proyecto a más tardar el jueves a las 6 de la tarde",
     dict(intent="create_task", deadline_date=day(2), deadline_time="18:00")),
    ("la fecha límite para pagar el seguro es el lunes", dict(intent="create_task", deadline_date=day(6))),
    ("recuérdame regar las plantas mañana a las 7", dict(intent="create_task", date=day(1), time="07:00", deadline_date=None)),
    ("cuándo juega el Barcelona", dict(intent="web_search")),
    ("cómo va a estar el clima hoy en Guatemala", dict(intent="web_search")),
    ("cuánto está el dólar hoy", dict(intent="web_search")),
    ("qué noticias hay de tecnología", dict(intent="web_search")),
]

MEMORY = "- Mi contador se llama Luis Pérez\n- Mi gecko se llama Rocky y come grillos"
# (pregunta, palabra que debe aparecer, palabra que no debe aparecer)
MEMORY_CASES = [
    ("cómo se llama mi contador", "luis", None),
    ("qué come mi gecko", "grillos", None),
    ("cómo se llama mi dentista", None, "dentista se llama"),
]

# Spec 003 (RF-12, RF-13, RF-63, RF-64, RNF-5): a dónde llega cada frase, con el mismo orden de lectura de Hermes:
# 1) hábitos (`Extras`), 2) pagos (`Bills`), 3) el modelo, y si crea una tarea, 4) `recurrence.parse` (serie)
# y 5) la repetición en minutos u horas (Insistir). Las frases son ficticias.
# (frase, ruta esperada): "habito", "pago", "recurrente", "insistir" o "tarea" (tarea normal, sin repetición).
ROUTE_CASES = [
    # Recurrentes (series de días o más).
    ("todos los días tomar la medicina", "recurrente"),
    ("pagar la luz el 5 de cada mes", "recurrente"),
    ("cada quincena revisar el botiquín", "recurrente"),
    ("martes por medio regar las plantas", "recurrente"),
    ("dos veces por semana lavar el coche", "recurrente"),  # Sin días: Hermes pregunta cuáles (RF-64).
    ("todos los días a las 8 tomar la medicina y repítemelo cada 30 minutos", "recurrente"),  # Serie con Insistir.
    ("cada lunes sacar la basura", "recurrente"),
    # Insistir (solo minutos u horas, RF-12).
    ("cada hora estirar las piernas", "insistir"),
    ("cada 20 minutos recuérdame estirarme", "insistir"),
    ("recuérdame llamar al taller mañana y repítemelo cada 15 minutos", "insistir"),
    ("insísteme cada 45 minutos con revisar el horno", "insistir"),
    # Hábitos (RF-13: el gancho de hábitos va antes que la serie).
    ("nuevo hábito: leer a las 9 de la noche", "habito"),
    ("nuevo hábito: estirarse todos los días a las 7 de la mañana", "habito"),
    ("créame el hábito de tomar agua", "habito"),
    ("quiero empezar el hábito de caminar todos los días", "habito"),
    # Pagos (RF-63: el gancho de pagos va antes que la serie; la cuenta «Luz» existe).
    ("pagué la luz 345", "pago"),
    ("ya pagué la luz", "pago"),
    ("pagué el agua de 120", "pago"),
    ("pagué el internet por 299.50", "pago"),
    # Controles: sin «cada», «los» ni «todos los», un día de la semana no crea serie.
    ("el martes regar las plantas", "tarea"),
    ("el miércoles lavar el coche", "tarea"),
]


def route_hooks() -> tuple[Extras, Bills]:
    """Los ganchos reales de hábitos y pagos, sobre una base en memoria (sin tocar los datos de Hermes)."""
    store = Store(":memory:")
    now = datetime(2026, 11, 10, 18, 30).astimezone()
    for name in ("Luz", "Agua", "Internet"):
        store.add_bill(int(now.timestamp()), name=name, amount=100.0, currency="Q", category="finanzas", every_months=1, day=5, next_due="2026-12-05", remind_days=3)
    extras = Extras(store, None, lambda: now, lambda text, *rest, **kw: text)
    bills = Bills(store, None, lambda: now, lambda text, *rest, **kw: text)
    bills.pay = lambda bill_id, amount=None: "pago"  # No se registra nada: solo se mide el camino.
    return extras, bills


def route_of(phrase: str, hooks: tuple[Extras, Bills], client: OllamaClient | None = None) -> str:
    """La ruta de una frase. Sin modelo se da por hecho que, si llega a él, crea una tarea."""
    extras, bills = hooks
    if extras.handle(phrase, NOW) is not None:
        return "habito"
    if bills.handle(phrase, NOW) is not None:
        return "pago"
    if client is not None:
        intent = client.interpret(phrase, NOW, PENDING, LAST, DEFAULT_CATEGORIES).get("intent")
        if intent != "create_task":
            return f"modelo:{intent}"
    if recurrence.parse(phrase) is not None:
        return "recurrente"
    return "insistir" if repeat_in_text(phrase) else "tarea"


def run_routes(client: OllamaClient | None) -> int:
    """Imprime el resultado por tipo y devuelve cuántos casos fallaron."""
    hooks = route_hooks()
    totals: dict[str, list[int]] = {}
    failed = 0
    for phrase, expected in ROUTE_CASES:
        try:
            got = route_of(phrase, hooks, client)
        except LLMError as exc:
            got = f"error: {exc}"
        good = got == expected
        failed += not good
        counts = totals.setdefault(expected, [0, 0])
        counts[0] += good
        counts[1] += 1
        print(f"{'ok    ' if good else 'FALLA '} ruta: {phrase}" + ("" if good else f"\n       esperado/obtenido: {expected} / {got}"))
    for kind, (good, total) in totals.items():
        print(f"Rutas {kind}: {good}/{total} correctas")
    return failed


def main() -> int:
    if "--sin-modelo" in sys.argv:
        return 1 if run_routes(None) else 0
    url = sys.argv[1] if len(sys.argv) > 1 else "http://127.0.0.1:11434"
    model = sys.argv[2] if len(sys.argv) > 2 else "hermes"
    client = OllamaClient(url, model, timeout=180)
    passed = 0
    durations = []
    for phrase, expected in CASES:
        start = time.perf_counter()
        try:
            got = client.interpret(phrase, NOW, PENDING, LAST, DEFAULT_CATEGORIES)
        except LLMError as exc:
            print(f"ERROR  {phrase}: {exc}")
            continue
        durations.append(time.perf_counter() - start)
        wrong = {k: (v, got.get(k)) for k, v in expected.items() if got.get(k) != v}
        if wrong:
            print(f"FALLA  {phrase}\n       esperado/obtenido: {wrong}")
        else:
            passed += 1
            print(f"ok     {phrase}")
    if durations:
        ordered = sorted(durations)
        print(f"\n{passed}/{len(CASES)} correctas. Mediana {ordered[len(ordered) // 2]:.1f} s, máximo {ordered[-1]:.1f} s")
    memory_passed = 0
    for question, must, must_not in MEMORY_CASES:
        answer = client.reply(question, [], MEMORY)
        lowered = answer.lower()
        good = (must is None or must in lowered) and (must_not is None or must_not not in lowered)
        memory_passed += good
        print(f"{'ok    ' if good else 'FALLA '} memoria: {question} -> {answer[:120]}")
    print(f"Memoria: {memory_passed}/{len(MEMORY_CASES)} correctas")
    routes_failed = run_routes(client)
    return 0 if passed == len(CASES) and memory_passed == len(MEMORY_CASES) and not routes_failed else 1


if __name__ == "__main__":
    raise SystemExit(main())
