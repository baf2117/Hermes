"""Cambios a las tareas desde la página local.

La página manda valores exactos (no texto libre), así que aquí no interviene el modelo: cada campo se
valida y las reglas de subtareas son las mismas que en Telegram.
"""
from __future__ import annotations

from typing import Any

from .assistant import URGENCIES, Assistant, clean_repeat
from .store import Task

MAX_TITLE = 200
MAX_ORDER = 500
# Fechas razonables: del año 2000 al 2100. Evita valores absurdos que romperían los avisos.
MIN_TIMESTAMP, MAX_TIMESTAMP = 946_684_800, 4_102_444_800


class EditError(ValueError):
    """Solicitud inválida; el mensaje se muestra tal cual en la página."""


def _task_id(payload: dict[str, Any]) -> int:
    value = payload.get("id")
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        raise EditError("Falta el número de la tarea.")
    return value


def _title(value: Any) -> str:
    if not isinstance(value, str) or not value.strip():
        raise EditError("El título no puede quedar vacío.")
    return " ".join(value.split())[:MAX_TITLE]


def _timestamp(value: Any, problem: str) -> int | None:
    if value is None:
        return None
    if isinstance(value, bool) or not isinstance(value, int) or not MIN_TIMESTAMP <= value <= MAX_TIMESTAMP:
        raise EditError(problem)
    return value


class TaskEditor:
    def __init__(self, assistant: Assistant):
        self.assistant = assistant
        self.store = assistant.store

    def _now(self) -> int:
        return int(self.assistant._now().timestamp())

    def _pending(self, payload: dict[str, Any]) -> Task:
        task = self.store.get_task(_task_id(payload))
        if task is None or task.status != "pending":
            raise EditError("Esa tarea ya no está pendiente. Recarga la página.")
        return task

    def apply(self, payload: Any) -> dict[str, Any]:
        if not isinstance(payload, dict):
            raise EditError("Solicitud inválida.")
        action = payload.get("action")
        handler = {
            "edit": self._edit,
            "done": lambda p: self._finish(p, "done"),
            "cancel": lambda p: self._finish(p, "cancelled"),
            "add_step": self._add_step,
            "reopen": self._reopen,
            "delete": self._delete,
            "restore": self._restore,
            "say": self._say,
        }.get(action)  # type: ignore[arg-type]
        if handler is None:
            raise EditError("Acción desconocida.")
        result = handler(payload)
        if isinstance(result, tuple):  # «say» también devuelve los números de las tareas nuevas.
            message, created = result
            return {"ok": True, "message": message, "created": created}
        return {"ok": True, "message": result}

    def _say(self, payload: dict[str, Any]) -> tuple[str, list[int]]:
        """Una orden escrita en la página: sigue el mismo camino que un mensaje de Telegram.

        Con «category» (campo de una tarjeta de categoría) las tareas nuevas y sus pasos quedan en esa
        categoría, diga lo que diga el modelo. Devuelve el mensaje y los números de las tareas nuevas
        de este envío y de sus pasos; los pasos añadidos a tareas que ya existían no cuentan.
        """
        text = payload.get("text")
        if not isinstance(text, str) or not text.strip():
            raise EditError("Escribe una tarea o una orden.")
        category = None
        if "category" in payload:
            raw = payload["category"]
            category = self.assistant._clean_category(raw)
            if category is None:
                shown = " ".join(raw.split()) if isinstance(raw, str) else ""
                if not shown:
                    raise EditError("Esa categoría ya no existe; usa la caja de arriba.")
                raise EditError(f"La categoría {shown} ya no existe; usa la caja de arriba.")
        with self.store.new_tasks(category) as ids:
            message = self.assistant.handle_text(" ".join(text.split())[:MAX_ORDER]).text
        new = set(ids)
        created = []
        for task_id in ids:
            task = self.store.get_task(task_id)
            if task is not None and (task.parent_id is None or task.parent_id in new):
                created.append(task_id)
        return message, created

    def _edit(self, payload: dict[str, Any]) -> str:
        task = self._pending(payload)
        changes: dict[str, Any] = {}
        if "title" in payload:
            changes["title"] = _title(payload["title"])
        if "category" in payload:
            category = self.assistant._clean_category(payload["category"])
            if category is None:
                raise EditError("Esa categoría no existe.")
            changes["category"] = category
        if "urgency" in payload:
            if payload["urgency"] not in URGENCIES:
                raise EditError("Urgencia inválida.")
            changes["urgency"] = payload["urgency"]
        due_at = task.due_at
        if "due_at" in payload:
            due_at = _timestamp(payload["due_at"], "Fecha de inicio inválida.")
            if due_at != task.due_at:
                changes.update(due_at=due_at, notified_at=None)  # Fecha nueva: se vuelve a avisar.
        deadline_at = task.deadline_at
        if "deadline_at" in payload:
            deadline_at = _timestamp(payload["deadline_at"], "Fecha de vencimiento inválida.")
            if deadline_at != task.deadline_at:
                changes.update(deadline_at=deadline_at, deadline_notified_at=None)
        if "repeat_minutes" in payload:
            raw = payload["repeat_minutes"]
            repeat = None if raw is None else clean_repeat(raw)
            if raw is not None and repeat is None:
                raise EditError("Intervalo de repetición inválido.")
            changes["repeat_minutes"] = repeat or None
            if repeat and due_at is None:
                # Igual que por Telegram: repetir sin fecha empieza a avisar desde ahora.
                changes.update(due_at=self._now(), notified_at=None)
        start = changes.get("due_at", due_at)
        if deadline_at is not None and start is not None and deadline_at < start:
            raise EditError("El vencimiento tiene que ser después del inicio.")
        if not changes:
            return "Sin cambios."
        now = self._now()
        self.store.update_task(task.id, now, **changes)
        if "category" in changes:
            for step in self.store.subtasks(task.id, "pending"):  # Los pasos siguen a su tarea.
                self.store.update_task(step.id, now, category=changes["category"])
        return f"Guardé «{changes.get('title', task.title)}»."

    def _finish(self, payload: dict[str, Any], status: str) -> str:
        return self.assistant._finish(self._pending(payload).id, status).text

    def _add_step(self, payload: dict[str, Any]) -> str:
        parent = self._pending(payload)
        title = _title(payload.get("title"))
        return self.assistant._add_subtasks({"task_id": parent.id, "subtasks": [title]}, title).text

    def _delete(self, payload: dict[str, Any]) -> str:
        """Borra una tarea, pendiente o terminada: deja de aparecer, con sus pasos. Se puede deshacer."""
        task = self.store.get_task(_task_id(payload))
        if task is None or task.deleted_at is not None:
            raise EditError("Esa tarea ya estaba borrada. Recarga la página.")
        self.store.delete_task(task.id, self._now())
        return f"Borré «{task.title}»."

    def _restore(self, payload: dict[str, Any]) -> str:
        task = self.store.get_task(_task_id(payload))
        if task is None or not self.store.restore_task(task.id, self._now()):
            raise EditError("Esa tarea no estaba borrada.")
        return f"Recuperé «{task.title}»."

    def _reopen(self, payload: dict[str, Any]) -> str:
        task = self.store.get_task(_task_id(payload))
        if task is None or task.status == "pending" or task.deleted_at is not None:
            raise EditError("Esa tarea ya está pendiente.")
        now = self._now()
        self.store.reopen(task.id, now)
        # Al terminar o cancelar una tarea se cierran con ella sus pasos pendientes, en el mismo instante.
        # Deshacerlo los regresa; los pasos que ya estaban hechos de antes se quedan hechos.
        for step in self.store.subtasks(task.id, task.status):
            if step.completed_at == task.completed_at:
                self.store.reopen(step.id, now)
        if task.parent_id is not None:
            parent = self.store.get_task(task.parent_id)
            if parent is not None and parent.status != "pending":
                self.store.reopen(parent.id, now)  # Un paso pendiente reabre la tarea que se completó sola.
        return f"«{task.title}» volvió a pendientes."
