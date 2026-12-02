"""Textos visibles, ids y clases de la página frente a la lista de referencia (spec 001, RNF-8).

La referencia (`tests/data/page_reference.json`) se tomó con `extraer(PAGE)` antes del rediseño.
El rediseño no puede quitar textos visibles ni ids o clases que use el script (RF-32, RF-33):
lo que cambie de nombre se registra en `RENAMES` y lo nuevo solo puede ser texto accesible
(`ACCESIBLES`).
"""
from __future__ import annotations

import json
import re
import unittest
from html.parser import HTMLParser
from pathlib import Path

from hermes.status import PAGE

REFERENCE = Path(__file__).parent / "data" / "page_reference.json"

# Tabla «antes → después» (plan, apartado 6): nombre viejo → nombre nuevo (None si se elimina).
# El nombre viejo no puede aparecer en ningún uso de la página (HTML, CSS ni script).
RENAMES: dict[str, str | None] = {
    "stage": None,  # T6: se retira el tema negro y dorado (`body.stage`); el script no la usaba.
    "--s-claude": "--data-1",  # T18: serie Claude del gráfico de Consumo (leyenda y tooltip).
    "--s-local": "--data-2",  # T18: serie Modelo local del gráfico de Consumo (leyenda y tooltip).
    "brand-dot": "brand-mark",  # T22: el punto de la cabecera pasa a ser la marca en SVG en línea.
    # T23: se retiran los alias viejos de `:root` (plan, apartado 6); sus usos ya eran tokens nuevos.
    "--card": "--surface",
    "--muted": "--ink-2",
    "--faint": "--ink-3",
    "--soft": "--surface-soft",
    "--bar": "--surface-soft",
    "--shadow": "--shadow-float",  # Solo en elementos flotantes.
    # Spec 003, T5 (plan 6.8): textos de Insistir retirados («repetir» pasa a «Insistir»).
    "Repetir el aviso": "Insistir",
    "No se repite": "No insistir",
    "Cada 15 min": "Insistir cada 15 min",
    "Cada 30 min": "Insistir cada 30 min",
    "Cada hora": "Insistir cada hora",
    "Cada 2 h": "Insistir cada 2 h",
    "Cada 3 h": "Insistir cada 3 h",
    "Cada 4 h": "Insistir cada 4 h",
    "Cada 6 h": "Insistir cada 6 h",
    "Cada 12 h": "Insistir cada 12 h",
    "Una vez al día": "Insistir una vez al día",
    "Cada ": "Insistir cada ",  # Opción de un intervalo poco común: «Insistir cada <N> min».
}

# Textos nuevos permitidos: solo para lectores de pantalla (`.sr-only` o `aria-*`), lista cerrada.
ACCESIBLES: set[str] = {
    "Cargando las tareas",  # T10: anuncio de carga de Tareas, solo para lectores de pantalla (RF-21).
    "Cargando los apuntes",  # T11: anuncio de carga de Apuntes, solo para lectores de pantalla (RF-47).
    "Cargando el consumo",  # T18: anuncio de carga de Consumo, solo para lectores de pantalla (RF-47).
    "Cargando el estado de la voz",  # T20: anuncio de carga de En vivo, solo para lectores de pantalla (RF-47).
}

# Spec 002 (RNF-3): textos visibles nuevos que permite el plan (apartado 5.7). Cada tarea añade los suyos;
# el script compone la parte variable (la categoría) con `+`, así que aquí va el literal fijo.
TEXTOS_SPEC_002: set[str] = {
    "Agregar tarea en ",  # T4: etiqueta accesible del «+» de cada tarjeta («Agregar tarea en <categoría>»).
    "Nueva tarea en ",  # T5: marcador y etiqueta accesible del campo de categoría («Nueva tarea en <categoría>…» y sin «…»).
    "Enviar a ",  # T5: etiqueta accesible de «Enviar» del campo de categoría («Enviar a <categoría>»).
    "En ",  # T6: prefijo del panel de respuesta de un envío desde una tarjeta («En <categoría>: »).
    "Cerrar",  # T5: etiqueta accesible del botón ✕ del campo de categoría.
    "Hermes está pensando…",  # T7: texto de espera, anuncio y etiqueta de la barra de carga.
    "Sigue pensando…",  # T7: texto de espera y anuncio a los 20 s de un envío.
    "Texto enviado: «",  # T8: línea del panel con el texto de un envío fallido («Texto enviado: «<texto>»»).
    "La categoría <categoría> ya no existe; usa la caja de arriba.",  # T8: error de RF-32 del servidor, que la página reconoce con su categoría.
    "Esa categoría ya no existe; usa la caja de arriba.",  # T8: el mismo error con la categoría vacía o nula.
    "No se ve con el filtro actual.",  # T9: línea tras la respuesta cuando una tarea nueva no cumple el filtro (RF-33).
}

# Spec 003 (RNF-8): textos visibles nuevos de la página (plan 6.8). Cada tarea añade los suyos.
TEXTOS_SPEC_003: set[str] = {
    "Insistir",  # T5: etiqueta del selector de Insistir del editor.
    "No insistir",  # T5: opción sin Insistir.
    "Insistir cada 15 min", "Insistir cada 30 min", "Insistir cada hora", "Insistir cada 2 h", "Insistir cada 3 h",
    "Insistir cada 4 h", "Insistir cada 6 h", "Insistir cada 12 h", "Insistir una vez al día",  # T5: opciones del selector.
    "Insistir cada ",  # T5: opción de un intervalo poco común («Insistir cada <N> min»).
    # T20: sección Recurrentes de Tareas (plan 6.3 y 6.6).
    "Recurrentes",  # Título de la sección, en el botón de minimizar.
    " serie", " series",  # Contador de la cabecera («3 series»).
    "Nueva",  # Botón de la cabecera (todavía sin formulario).
    "Nueva tarea recurrente",  # Etiqueta accesible de «Nueva».
    " las tareas recurrentes",  # Etiqueta accesible del botón de minimizar («Minimizar las tareas recurrentes»).
    "Editar serie ",  # Etiqueta accesible del título de cada fila («Editar serie <título>»).
    "Pausar serie ", "Reanudar serie ",  # Etiquetas accesibles del botón de pausa de cada fila.
    "Todavía no tienes tareas recurrentes.",  # Estado vacío (RF-47).
    "Escribe, por ejemplo, «cada lunes sacar la basura», o crea una con Nueva.",
    # T21: formulario de la serie (plan 6.3 y 6.6).
    "Editar recurrente",  # Cabecera al editar («Nueva tarea recurrente» al crear, ya registrada).
    "Cada cuánto",  # Leyenda del intervalo.
    "Tipo de intervalo",  # Etiqueta accesible del selector del tipo.
    "Cada N días", "Cada N semanas", "Días de la semana", "Un día del mes",  # Opciones del tipo.
    "Cada", "días", "día",  # Antes del número y su unidad («Cada 5 días»).
    "Número de ",  # Etiqueta accesible del número («Número de días»).
    "Día", "Día del mes",  # Campo del día del mes y su etiqueta accesible.
    "L", "M", "X", "J", "V", "S", "D",  # Botones de los días de la semana.
    "Modo", "Desde que se completa", "Fecha fija",  # Modo de la serie.
    "Estos intervalos van siempre en fecha fija.",  # Ayuda cuando el modo no se elige.
    "Hora de aviso", "Sin hora", "Sin hora, sale en el resumen de la mañana.",
    "Fecha límite", "días después de aparecer", "Sin fecha límite",
    "Quitar paso: ", "Quitar paso",  # Etiqueta accesible y título del botón de cada paso.
    "Borrar serie", "Guardar",
    "¿Borrar la serie «", "»? No saldrán más copias; la que esté pendiente se queda como tarea normal.",
    # Errores de campo que la página comprueba antes de enviar (los mismos que el servidor).
    "Escribe el título de la serie.", "Marca al menos un día de la semana.",
    "Elige el día del mes, del 1 al 31.", "Elige de ", " a ", "Máximo ", " pasos.",
    "La fecha límite va de 0 a 30 días después de aparecer.",
    # T22: copia con solo el día («Hoy», «Mañana», «jue 12 nov») y marcas 🔁.
    "mañana",  # Día de una copia sin hora; con mayúscula inicial sale «Mañana».
    # T23: diálogo de elección al cancelar una copia o guardar un cambio de plantilla (plan 5.4 y 6.9).
    "» es recurrente (🔁 ", "). ¿La cancelo solo esta vez o para siempre?",  # Pregunta de cancelar (««X» es recurrente (🔁 cada 5 días). ...»).
    "» es recurrente. ¿Guardo el cambio solo esta vez o también las próximas?",  # Pregunta del editor.
    "Solo esta vez", "Para siempre", "También las próximas", "No",  # Botones.
    "Cancelar «", "» solo esta vez", "» para siempre", "No cancelar «",  # Etiquetas accesibles de cancelar.
    "Guardar el cambio de «", "» solo en esta tarea", "» también en las próximas",  # Etiquetas accesibles del editor.
    "Esa tarea ya cambió",  # Aviso de una acción tardía (RF-67).
    # Corrección de T23: copia de una serie en pausa (o con el interruptor apagado) se cancela, no se borra (RF-33).
    "¿Cancelar «", "»? Quedará en Terminadas.", "Cancelar tarea",
}

# Atributos del HTML cuyo texto se ve o se lee en voz alta.
TEXT_ATTRS = ("aria-label", "placeholder", "title", "alt")
# Llamadas del script cuyos argumentos de texto son selectores.
SELECTOR_CALLS = ("querySelector", "querySelectorAll", "closest", "matches")
CLASS_NAME = re.compile(r"-?[A-Za-z_][\w-]*")
# Valores de estilo del script (colores y medidas): son geometría o paleta, no textos ni nombres.
STYLE_VALUE = re.compile(r"#[0-9a-fA-F]{3,8}|-?[\d.]*(px|%|ms|s|em|rem|vh|vw|dvh)")
TECH_CHARS = set("-_/.:#[]=()")


# ---------- Lectura del script ----------

def js_literals(source: str) -> list[tuple[int, int, str]]:
    """Literales de cadena del script: (inicio, fin, contenido sin comillas). Salta comentarios y expresiones regulares."""
    found: list[tuple[int, int, str]] = []
    i, n, prev = 0, len(source), ""
    while i < n:
        ch = source[i]
        if source.startswith("//", i):
            end = source.find("\n", i)
            i = n if end < 0 else end
        elif source.startswith("/*", i):
            end = source.find("*/", i + 2)
            i = n if end < 0 else end + 2
        elif ch in "\"'`":
            j = i + 1
            while j < n and source[j] != ch:
                j += 2 if source[j] == "\\" else 1
            found.append((i, j + 1, source[i + 1:j]))
            i, prev = j + 1, ch
        elif ch == "/" and (prev == "" or prev in "(,=:!&|?;{}[+-*%<>~^" or source[max(0, i - 7):i].rstrip().endswith("return")):
            j, in_class = i + 1, False
            while j < n and (in_class or source[j] != "/") and source[j] != "\n":
                if source[j] == "\\":
                    j += 1
                elif source[j] == "[":
                    in_class = True
                elif source[j] == "]":
                    in_class = False
                j += 1
            i, prev = j + 1, "/"
        else:
            if not ch.isspace():
                prev = ch
            i += 1
    return found


def call_args(source: str, start: int) -> list[tuple[int, int]]:
    """Tramos (inicio, fin) de cada argumento de la llamada cuyo paréntesis abre en `start`."""
    spans, depth, i, begin = [], 0, start, start + 1
    literal_at = {a: b for a, b, _ in js_literals(source[start:start + 2000])}
    while i < len(source):
        if i - start in literal_at:
            i = start + literal_at[i - start]
            continue
        ch = source[i]
        if ch in "([{":
            depth += 1
        elif ch in ")]}":
            depth -= 1
            if depth == 0:
                spans.append((begin, i))
                return spans
        elif ch == "," and depth == 1:
            spans.append((begin, i))
            begin = i + 1
        i += 1
    return spans


def is_token(value: str) -> bool:
    """Cadena técnica de una palabra (eventos, atributos, claves, rutas): solo se vigila que no desaparezca."""
    if not value.isascii() or any(c.isspace() for c in value):
        return False
    return value == value.lower() or value == value.upper() or any(c in TECH_CHARS for c in value)


def script_parts(script: str) -> tuple[set[str], set[str], set[str], set[str]]:
    """Del script: (textos, fichas técnicas, ids, clases)."""
    literals = js_literals(script)
    ids: set[str] = set()
    classes: set[str] = set()
    used: set[int] = set()  # Inicio de los literales que son ids, clases o selectores.

    def literals_in(a: int, b: int) -> list[tuple[int, int, str]]:
        return [lit for lit in literals if a <= lit[0] and lit[1] <= b]

    def add_classes(a: int, b: int) -> None:
        for start, _, value in literals_in(a, b):
            used.add(start)
            classes.update(word for word in value.split() if CLASS_NAME.fullmatch(word))

    for match in re.finditer(r"(?<![\w.$])\$\(|\bgetElementById\(", script):
        args = call_args(script, match.end() - 1)
        if args:
            first = literals_in(*args[0])
            if len(first) == 1 and script[args[0][0]:args[0][1]].strip() == script[first[0][0]:first[0][1]]:
                used.add(first[0][0])
                ids.add(first[0][2])
    for match in re.finditer(r"\.(%s)\(" % "|".join(SELECTOR_CALLS), script):
        args = call_args(script, match.end() - 1)
        if args:
            for start, _, value in literals_in(*args[0]):
                used.add(start)
                ids.update(re.findall(r"#(-?[A-Za-z_][\w-]*)", value))
                classes.update(re.findall(r"\.(-?[A-Za-z_][\w-]*)", value))
    for match in re.finditer(r"\.classList\.(?:add|remove|toggle|contains|replace)\(", script):
        args = call_args(script, match.end() - 1)
        for a, b in args[:1] if "toggle" in match.group() else args:
            add_classes(a, b)
    for match in re.finditer(r"\.className\s*\+?=", script):
        end = script.find(";", match.end())
        add_classes(match.end(), len(script) if end < 0 else end)
    for match in re.finditer(r"(?<![\w.$])text\(", script):
        args = call_args(script, match.end() - 1)
        if len(args) >= 2:
            add_classes(*args[1])

    texts: set[str] = set()
    tokens: set[str] = set()
    for start, _, value in literals:
        if start in used or "var(--" in value or STYLE_VALUE.fullmatch(value) or not any(c.isalpha() for c in value):
            continue
        (tokens if is_token(value) else texts).add(value)
    return texts, tokens, ids, classes


# ---------- Lectura del HTML ----------

class _PageHTML(HTMLParser):
    """Textos visibles, ids y clases del HTML (sin el CSS ni el script)."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.texts: set[str] = set()
        self.ids: set[str] = set()
        self.classes: set[str] = set()

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        for name, value in attrs:
            value = (value or "").strip()
            if name == "id" and value:
                self.ids.add(value)
            elif name == "class":
                self.classes.update(value.split())
            elif name in TEXT_ATTRS and value:
                self.texts.add(" ".join(value.split()))

    handle_startendtag = handle_starttag

    def handle_data(self, data: str) -> None:
        data = " ".join(data.split())
        if data:
            self.texts.add(data)


def split_page(page: str) -> tuple[str, str]:
    """(HTML sin <style> ni <script>, contenido de los <script>)."""
    scripts = re.findall(r"<script>(.*?)</script>", page, re.S)
    html = re.sub(r"<(style|script)>.*?</\1>", "", page, flags=re.S)
    return html, "\n".join(scripts)


def extraer(page: str) -> dict[str, list[str]]:
    """Textos visibles, fichas técnicas del script, ids y clases que usa el script (plan 3.4)."""
    html, script = split_page(page)
    parser = _PageHTML()
    parser.feed(html)
    parser.close()
    texts, tokens, ids, classes = script_parts(script)
    return {
        "textos": sorted(parser.texts | texts),
        "fichas": sorted(tokens - parser.texts - texts),
        "ids": sorted(parser.ids | ids),
        "clases_script": sorted(classes),
    }


# ---------- Comparación ----------

def name_pattern(name: str) -> re.Pattern[str]:
    """El nombre como palabra entera de un id, una clase o una propiedad CSS (`stage` no casa con `stage-wrap`)."""
    return re.compile(r"(?<![\w-])%s(?![\w-])" % re.escape(name.lstrip(".#")))


def comparar(ref: dict, ahora: dict, page: str, renames: dict[str, str | None], accesibles: set[str]) -> list[str]:
    """Diferencias no permitidas entre la referencia y la página actual (vacía = todo bien)."""
    errors: list[str] = []
    old = [name_pattern(name) for name in renames]
    renamed = lambda value: any(p.search(value) for p in old)
    for name, new in renames.items():
        if name_pattern(name).search(page):
            errors.append(f"El nombre viejo {name!r} sigue en la página.")
        if new is not None and not name_pattern(new).search(page):
            errors.append(f"El nombre nuevo {new!r} no aparece en la página.")
    for key, label in (("textos", "el texto"), ("fichas", "la cadena del script"), ("ids", "el id"), ("clases_script", "la clase del script")):
        for value in sorted(set(ref[key]) - set(ahora[key])):
            if not renamed(value):
                errors.append(f"Ya no está {label} {value!r}.")
    for value in sorted(set(ahora["textos"]) - set(ref["textos"]) - accesibles):
        errors.append(f"Texto nuevo que no está en ACCESIBLES: {value!r}")
    return errors


# ---------- Pruebas ----------

class ExtractionTests(unittest.TestCase):
    def test_literals_skip_comments_and_regex(self):
        script = 'a("uno"); // "comentario"\n/* "otro" */ b = x.replace(/["\']/g, \'dos\'); c = `tres`; return /"/.test(y) ? "cuatro" : "";'
        self.assertEqual([v for _, _, v in js_literals(script)], ["uno", "dos", "tres", "cuatro", ""])

    def test_escaped_quote_inside_literal(self):
        self.assertEqual([v for _, _, v in js_literals(r'x = "di \"hola\""; y = "z";')], [r'di \"hola\"', "z"])

    def test_classes_ids_and_texts_from_script(self):
        page = (
            '<body><p id="p1" class="a b" title="Pista">Hola <b>mundo</b></p><style>.x{}</style>'
            '<script>$("ask-text").textContent = "Escribe algo";\n'
            'const cell = text("button", "cal-day" + (isToday ? " today" : ""), "Hoy");\n'
            'el.classList.toggle("show", ok); el.className = calm ? "primary" : "danger";\n'
            'document.querySelectorAll("#view-apuntes .ap-page").forEach(x => x.addEventListener("click", f));\n'
            'el.style.background = "var(--s-" + key + ")"; el.style.top = "0px"; c = "#e05d5d";</script></body>'
        )
        got = extraer(page)
        self.assertEqual(got["textos"], ["Escribe algo", "Hola", "Hoy", "Pista", "mundo"])
        self.assertEqual(got["fichas"], ["button", "click"])
        self.assertEqual(got["ids"], ["ask-text", "p1", "view-apuntes"])
        self.assertEqual(got["clases_script"], ["ap-page", "cal-day", "danger", "primary", "show", "today"])

    def test_known_cases_of_the_real_page(self):
        got = extraer(PAGE)
        self.assertIn("Escribe una tarea o una orden…", got["textos"])  # Texto del HTML.
        self.assertIn("La sesión terminó; entra de nuevo.", got["textos"])  # Texto que genera el script.
        self.assertIn("ask-text", got["ids"])  # Id que usa el script con $("…").
        self.assertIn("cal-nav", got["clases_script"])  # Clase que pone el script con text(tag, "clase", …).
        self.assertIn("show", got["clases_script"])  # Clase de classList.
        self.assertNotIn("stage", got["clases_script"])  # Solo la usa el CSS.


class CompareTests(unittest.TestCase):
    REF = {"textos": ["Hola", "Usa la .old-x"], "fichas": ["click"], "ids": ["a"], "clases_script": ["old-x", "keep"]}

    def now(self, **change):
        data = {"textos": ["Hola", "Usa la .new-x"], "fichas": ["click"], "ids": ["a"], "clases_script": ["new-x", "keep"]}
        data.update(change)
        return data

    def test_registered_rename_is_accepted(self):
        page = '<b class="new-x keep" id="a">Hola</b>'
        self.assertEqual(comparar(self.REF, self.now(), page, {"old-x": "new-x"}, set()), ["Texto nuevo que no está en ACCESIBLES: 'Usa la .new-x'"])
        self.assertEqual(comparar(self.REF, self.now(), page, {"old-x": "new-x"}, {"Usa la .new-x"}), [])

    def test_old_name_still_used_is_reported(self):
        page = '<b class="new-x keep" id="a">Hola</b><script>el.className = "old-x";</script>'
        errors = comparar(self.REF, self.now(), page, {"old-x": "new-x"}, {"Usa la .new-x"})
        self.assertEqual(errors, ["El nombre viejo 'old-x' sigue en la página."])

    def test_old_name_is_a_whole_word(self):
        self.assertIsNone(name_pattern("stage").search('<div class="stage-wrap"></div>'))
        self.assertIsNotNone(name_pattern("stage").search('<body class="stage">'))
        self.assertIsNotNone(name_pattern("--s-claude").search("background:var(--s-claude)"))

    def test_missing_new_name_and_unregistered_changes(self):
        errors = comparar(self.REF, self.now(ids=[], clases_script=["keep"], fichas=[]), "", {"old-x": "new-x"}, {"Usa la .new-x"})
        self.assertEqual(errors, ["El nombre nuevo 'new-x' no aparece en la página.", "Ya no está la cadena del script 'click'.", "Ya no está el id 'a'."])

    def test_removed_name_without_replacement(self):
        self.assertEqual(comparar(self.REF, self.now(), "x", {"old-x": None}, {"Usa la .new-x"}), [])


class PageReferenceTests(unittest.TestCase):
    def test_page_matches_reference(self):
        ref = json.loads(REFERENCE.read_text(encoding="utf-8"))
        errors = comparar(ref, extraer(PAGE), PAGE, RENAMES, ACCESIBLES | TEXTOS_SPEC_002 | TEXTOS_SPEC_003)
        self.assertEqual(errors, [], "\n".join(errors))

    def test_spec_002_texts_are_in_the_page(self):
        """Cada texto de TEXTOS_SPEC_002 sigue en la página (si se quita, se quita de la lista)."""
        texts = set(extraer(PAGE)["textos"])
        for value in sorted(TEXTOS_SPEC_002):
            self.assertIn(value, texts)
        self.assertFalse(TEXTOS_SPEC_002 & ACCESIBLES)

    def test_spec_003_texts_are_in_the_page(self):
        """Cada texto de TEXTOS_SPEC_003 sigue en la página y no se repite en las otras listas."""
        texts = set(extraer(PAGE)["textos"])
        for value in sorted(TEXTOS_SPEC_003):
            self.assertIn(value, texts)
        self.assertFalse(TEXTOS_SPEC_003 & (ACCESIBLES | TEXTOS_SPEC_002))

    def test_deleting_a_paused_series_copy_asks_to_cancel(self):
        """Borrar una copia vinculada sin pregunta de alcance confirma «Cancelar», no «Borrar» (RF-33)."""
        start = PAGE.index('$("ed-delete").onclick')
        block = PAGE[start:PAGE.index("function addStep", start)]
        self.assertIn('"¿Cancelar «" + t.title + "»? Quedará en Terminadas."', block)
        self.assertIn('"Cancelar tarea"', block)
        # La confirmación de borrar de hoy sigue para las tareas normales y desvinculadas.
        self.assertIn('"¿Borrar «" + t.title + "»? Dejará de aparecer en la página." + extra)) return;\n  toast', block)

    def test_recurring_section_sits_below_groups(self):
        """La sección Recurrentes (T20) va debajo de `#groups`, se oculta y se recuerda minimizada (RF-42, RF-47, RF-50)."""
        self.assertIn('<section id="recurring"', PAGE)
        self.assertLess(PAGE.index('id="groups"'), PAGE.index('<section id="recurring"'))
        for fragment in ('"hermes-recurring-closed"', '"pause:s" + ', '"new-series"', '"series_pause"', '"series_resume"'):
            self.assertIn(fragment, PAGE)

    def test_series_form_is_a_dialog_with_the_fields_in_plan_order(self):
        """El formulario de la serie (T21) es un `<dialog>` con los campos en el orden del plan 6.3 (RF-52, RF-53)."""
        self.assertIn('<dialog id="series-form"', PAGE)
        order = ["sf-title", "sf-category", "sf-repeat", "sf-urgency", "sf-kind", "sf-days", "sf-month-day", "sf-every",
                 "sf-mode", "sf-remind", "sf-deadline", "sf-steps", "sf-delete", "sf-save"]
        positions = [PAGE.index('id="%s"' % name) for name in order]
        self.assertEqual(positions, sorted(positions))
        self.assertGreater(positions[0], PAGE.index('<dialog id="series-form"'))
        for name in ("sf-title", "sf-every", "sf-month-day", "sf-remind", "sf-deadline"):
            self.assertRegex(PAGE, r'<input[^>]*id="%s"[^>]*aria-describedby="[^"]*sf-err-' % name)
        self.assertEqual(len(re.findall(r'<button[^>]*class="sf-day"[^>]*data-day="\d"[^>]*aria-pressed="false"', PAGE)), 7)
        self.assertIn("DT_DAYS[(Number(b.dataset.day) + 1) % 7]", PAGE)  # El nombre completo de cada día, para lectores de pantalla.

    def test_series_form_starts_every_at_one_when_empty(self):
        """«Nueva» y el cambio de tipo con «Cada N» vacío lo dejan en 1; al editar se mantiene el valor de la serie."""
        self.assertIn('$("sf-every").value = series ? String(series.every) : "1";', PAGE)
        self.assertIn('if (!$("sf-every").value.trim()) $("sf-every").value = "1";', PAGE)

    def test_series_form_sends_the_actions_and_shows_server_fields(self):
        """Crear, guardar y borrar van por `/tasks`; el `field` del servidor llega a la página y el foco vuelve al control (RF-53, RF-59)."""
        for fragment in ('"series_create"', '"series_update"', '"series_delete"', "openSeriesForm = ", '"aria-invalid"',
                         '"aria-busy"', "{ field: data.field }", '"series-form", "ask"', 'await ask("¿Borrar la serie «"'):
            self.assertIn(fragment, PAGE)

    def test_insistir_uses_bell_and_not_repeat_icon(self):
        """Insistir lleva 🔔 en la tarjeta y en Terminadas; 🔁 no se usa para Insistir (RF-2)."""
        self.assertEqual(PAGE.count('"🔔 " + interval(t.repeat_minutes)'), 2)
        self.assertNotRegex(PAGE, r'"🔁[^"]*" \+ interval\(')  # 🔁 es de las series, nunca de Insistir.

    def test_series_mark_in_card_and_finished_rows(self):
        """«🔁 cada 5 días» en la copia activa y solo «🔁» en Terminadas si sigue vinculada; sin marca si se apagó (RF-48, RF-50)."""
        self.assertIn("function seriesMark(t, finished)", PAGE)
        self.assertIn('if (!info || !info.enabled || t.series_id === null || t.series_id === undefined) return null;', PAGE)
        self.assertIn('return finished ? "🔁" : "🔁 " + s.interval_text;', PAGE)
        self.assertIn("const mark = seriesMark(t, false);", PAGE)  # metaLine: tarjeta y Atrasadas
        self.assertIn("const mark = seriesMark(t, true);", PAGE)  # finishedRow: Terminadas

    def test_all_day_copy_shows_only_the_day(self):
        """La copia con solo el día muestra «Hoy», «Mañana» o «jue 12 nov», vence al final de su día y cuenta en «Para hoy» (RF-18, RF-25)."""
        for fragment in ("function dueDay(ts, nowTs)", "t.all_day ? t.due_at + 86399 : t.due_at",
                         "startsToday = t => t.all_day ?", "capitalize(dayName(ts, nowTs))"):
            self.assertIn(fragment, PAGE)

    def test_editor_start_is_a_date_for_all_day_copies(self):
        """El «Inicio» de una copia sin hora es de tipo fecha y se guarda con `due_day` (RF-40)."""
        for fragment in ('$("ed-due").type = t.all_day ? "date" : "datetime-local"', "body.due_day = value", "toDayInput(t.due_at)"):
            self.assertIn(fragment, PAGE)

    def test_choice_dialog_asks_before_cancelling_or_saving_a_copy(self):
        """El diálogo `#choice` (T23) pregunta al cancelar una copia (RF-33) y al guardar un cambio de plantilla (RF-38)."""
        self.assertIn('<dialog id="choice"', PAGE)
        self.assertRegex(PAGE, r'<dialog id="choice"[^>]*aria-labelledby="choice-text"')
        self.assertRegex(PAGE, r'<button[^>]*id="choice-close"[^>]*aria-label="Cerrar"')
        for fragment in ("function choose(message, options)", '"editor", "series-form", "ask", "choice", "rc-photo"',
                         'action: "copy_cancel"', '"once"', '"forever"', '"forward"', "body.scope = scope",
                         '["title", "category", "urgency", "repeat_minutes"].some(', "function seriesOf(t)",
                         "function lateAction(e)", '"Esa tarea ya cambió"'):
            self.assertIn(fragment, PAGE)

    def test_question_expires_after_two_minutes(self):
        """Tras `awaits: true` en `say` o `speak`, a los 120 s la página llama a `question_expired` y muestra su texto (RF-39, RF-65)."""
        for fragment in ("const QUESTION_MS = 120000;", "function watchQuestion(awaits)", 'action: "question_expired"'):
            self.assertIn(fragment, PAGE)
        self.assertEqual(PAGE.count("watchQuestion(data.awaits)"), 2)  # sendOrder y talkSend.

    def test_tables_are_consistent(self):
        ref = json.loads(REFERENCE.read_text(encoding="utf-8"))
        self.assertTrue(ref["textos"] and ref["ids"] and ref["clases_script"])
        self.assertFalse(ACCESIBLES & set(ref["textos"]), "ACCESIBLES solo admite textos nuevos.")
        self.assertFalse(set(RENAMES) & {v for v in RENAMES.values() if v}, "Un nombre no puede ser viejo y nuevo a la vez.")

    def test_accesibles_are_only_for_screen_readers(self):
        """Cada texto de ACCESIBLES está en la página dentro de un `.sr-only` o de un atributo `aria-*` (no se ve)."""
        html, _ = split_page(PAGE)
        for value in sorted(ACCESIBLES):
            sr_only = re.search(r'<(\w+)[^>]*class="[^"]*\bsr-only\b[^"]*"[^>]*>\s*%s\s*</\1>' % re.escape(value), html)
            aria = re.search(r'\saria-[\w-]+="%s"' % re.escape(value), html)
            self.assertTrue(sr_only or aria, f"{value!r} no está en un .sr-only ni en un aria-*.")


if __name__ == "__main__":
    unittest.main()
