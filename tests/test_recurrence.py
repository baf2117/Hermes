"""Tests de la lógica pura de las recurrentes (fechas y ciclo de vida), sin base ni reloj."""
from __future__ import annotations

import sys
import unittest
from datetime import date, datetime, time, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from hermes import recurrence as rc
from hermes.recurrence import Rule

# Calendario de referencia (2026): 2 nov = lunes, 3 = martes, 6 = viernes, 9 = lunes.
LUN = date(2026, 11, 2)
MAR = date(2026, 11, 3)
VIE = date(2026, 11, 6)
TZ = timezone(timedelta(hours=-6))


def rule(kind: str, every: int = 1, weekdays: tuple[int, ...] = (), month_day: int | None = None,
         mode: str = "fixed", anchor: date = LUN) -> Rule:
    return Rule(kind=kind, every=every, weekdays=weekdays, month_day=month_day, mode=mode, anchor=anchor)


class LimitsTests(unittest.TestCase):
    def test_limits(self) -> None:
        self.assertEqual(rc.LIMITS["days"], (1, 365))
        self.assertEqual(rc.LIMITS["weeks"], (1, 52))
        self.assertEqual(rc.LIMITS["weekdays"], (1, 52))
        self.assertEqual(rc.LIMITS["monthday"], (1, 12))
        self.assertEqual(rc.DEADLINE_DAYS, (0, 30))

    def test_module_is_pure(self) -> None:
        source = Path(rc.__file__).read_text(encoding="utf-8")
        for forbidden in ("import store", "from .store", "from hermes.store", "import urllib", "import socket",
                          "import requests", "import http", "datetime.now", "time.time", "date.today"):
            self.assertNotIn(forbidden, source)


class SeriesDatesTests(unittest.TestCase):
    def test_days_every_n(self) -> None:
        r = rule("days", 5, anchor=LUN)
        self.assertTrue(rc.is_date(r, LUN))
        self.assertTrue(rc.is_date(r, LUN + timedelta(days=10)))
        self.assertFalse(rc.is_date(r, LUN + timedelta(days=3)))
        self.assertFalse(rc.is_date(r, LUN - timedelta(days=5)))

    def test_weeks_every_n(self) -> None:
        r = rule("weeks", 2, anchor=LUN)
        self.assertTrue(rc.is_date(r, LUN + timedelta(days=14)))
        self.assertFalse(rc.is_date(r, LUN + timedelta(days=7)))

    def test_weekdays_every_n_weeks(self) -> None:
        r = rule("weekdays", 2, weekdays=(1, 4), anchor=LUN)  # martes y viernes, cada 2 semanas
        self.assertTrue(rc.is_date(r, MAR))
        self.assertTrue(rc.is_date(r, VIE))
        self.assertFalse(rc.is_date(r, MAR + timedelta(days=7)))
        self.assertTrue(rc.is_date(r, MAR + timedelta(days=14)))
        self.assertFalse(rc.is_date(r, LUN))  # lunes no es de los días
        self.assertFalse(rc.is_date(r, MAR - timedelta(days=14)))  # antes de la semana de referencia

    def test_monthday_every_n_months(self) -> None:
        r = rule("monthday", 3, month_day=15, anchor=date(2026, 1, 1))
        self.assertTrue(rc.is_date(r, date(2026, 1, 15)))
        self.assertTrue(rc.is_date(r, date(2026, 4, 15)))
        self.assertFalse(rc.is_date(r, date(2026, 2, 15)))
        self.assertFalse(rc.is_date(r, date(2026, 4, 14)))

    def test_monthday_short_months_use_last_day(self) -> None:
        r = rule("monthday", 1, month_day=31, anchor=date(2026, 1, 1))
        self.assertTrue(rc.is_date(r, date(2026, 2, 28)))
        self.assertTrue(rc.is_date(r, date(2026, 4, 30)))
        self.assertFalse(rc.is_date(r, date(2026, 4, 29)))
        self.assertTrue(rc.is_date(r, date(2028, 2, 29)))  # bisiesto
        self.assertFalse(rc.is_date(r, date(2028, 2, 28)))

    def test_days_29_and_30(self) -> None:
        r29 = rule("monthday", 1, month_day=29, anchor=date(2027, 1, 1))
        self.assertTrue(rc.is_date(r29, date(2027, 2, 28)))      # 2027 no es bisiesto
        self.assertTrue(rc.is_date(r29, date(2027, 3, 29)))
        r30 = rule("monthday", 1, month_day=30, anchor=date(2028, 1, 1))
        self.assertTrue(rc.is_date(r30, date(2028, 2, 29)))      # bisiesto
        self.assertFalse(rc.is_date(r30, date(2028, 3, 29)))

    def test_next_date_days(self) -> None:
        r = rule("days", 5, anchor=LUN)
        self.assertEqual(rc.next_date(r, LUN, True), LUN)
        self.assertEqual(rc.next_date(r, LUN, False), LUN + timedelta(days=5))
        self.assertEqual(rc.next_date(r, LUN + timedelta(days=1), True), LUN + timedelta(days=5))
        self.assertEqual(rc.next_date(r, LUN + timedelta(days=5), True), LUN + timedelta(days=5))
        self.assertEqual(rc.next_date(r, LUN - timedelta(days=30), True), LUN)

    def test_next_date_weeks(self) -> None:
        r = rule("weeks", 2, anchor=LUN)
        self.assertEqual(rc.next_date(r, LUN, False), LUN + timedelta(days=14))
        self.assertEqual(rc.next_date(r, LUN + timedelta(days=15), True), LUN + timedelta(days=28))

    def test_next_date_weekdays(self) -> None:
        r = rule("weekdays", 1, weekdays=(0, 3), anchor=LUN)  # lunes y jueves
        self.assertEqual(rc.next_date(r, LUN, True), LUN)
        self.assertEqual(rc.next_date(r, LUN, False), date(2026, 11, 5))
        self.assertEqual(rc.next_date(r, date(2026, 11, 5), False), date(2026, 11, 9))

    def test_next_date_weekdays_every_two_weeks(self) -> None:
        r = rule("weekdays", 2, weekdays=(1,), anchor=LUN)
        self.assertEqual(rc.next_date(r, MAR, False), date(2026, 11, 17))
        self.assertEqual(rc.next_date(r, date(2026, 11, 4), True), date(2026, 11, 17))

    def test_next_date_weekdays_before_anchor_week(self) -> None:
        r = rule("weekdays", 2, weekdays=(0,), anchor=date(2026, 11, 16))
        self.assertEqual(rc.next_date(r, LUN, True), date(2026, 11, 16))

    def test_next_date_weekdays_every_52_weeks(self) -> None:
        r = rule("weekdays", 52, weekdays=(0,), anchor=LUN)
        self.assertEqual(rc.next_date(r, LUN, False), LUN + timedelta(weeks=52))

    def test_next_date_monthday(self) -> None:
        r = rule("monthday", 1, month_day=31, anchor=date(2026, 1, 1))
        self.assertEqual(rc.next_date(r, date(2026, 1, 31), False), date(2026, 2, 28))
        self.assertEqual(rc.next_date(r, date(2026, 2, 28), False), date(2026, 3, 31))
        self.assertEqual(rc.next_date(r, date(2028, 1, 31), False), date(2028, 2, 29))

    def test_next_date_monthday_every_12_months(self) -> None:
        r = rule("monthday", 12, month_day=10, anchor=date(2026, 3, 1))
        self.assertEqual(rc.next_date(r, date(2026, 3, 10), False), date(2027, 3, 10))
        self.assertEqual(rc.next_date(r, date(2026, 3, 11), True), date(2027, 3, 10))

    def test_last_between(self) -> None:
        r = rule("weekdays", 1, weekdays=(0,), anchor=LUN)
        self.assertEqual(rc.last_between(r, LUN, date(2026, 11, 20)), date(2026, 11, 16))
        self.assertEqual(rc.last_between(r, LUN, LUN), LUN)
        self.assertIsNone(rc.last_between(r, MAR, date(2026, 11, 8)))

    def test_last_between_days(self) -> None:
        r = rule("days", 5, anchor=LUN)
        self.assertEqual(rc.last_between(r, LUN, LUN + timedelta(days=12)), LUN + timedelta(days=10))
        self.assertIsNone(rc.last_between(r, LUN + timedelta(days=1), LUN + timedelta(days=4)))

    def test_last_between_monthday(self) -> None:
        r = rule("monthday", 1, month_day=15, anchor=date(2026, 1, 1))
        self.assertEqual(rc.last_between(r, date(2026, 1, 1), date(2026, 4, 1)), date(2026, 3, 15))


class FirstAppearanceTests(unittest.TestCase):
    def test_days_and_weeks_appear_today(self) -> None:
        for kind in ("days", "weeks"):
            anchor, first = rc.first_appearance(rule(kind, 3, mode="completion"), MAR)
            self.assertEqual((anchor, first), (MAR, MAR))

    def test_every_monday_said_on_monday(self) -> None:
        anchor, first = rc.first_appearance(rule("weekdays", 1, weekdays=(0,)), LUN)
        self.assertEqual(first, LUN)
        self.assertEqual(anchor, LUN)

    def test_every_monday_said_on_tuesday(self) -> None:
        anchor, first = rc.first_appearance(rule("weekdays", 1, weekdays=(0,)), MAR)
        self.assertEqual(first, date(2026, 11, 9))
        self.assertEqual(anchor, date(2026, 11, 9))

    def test_tuesday_every_two_weeks_said_on_friday(self) -> None:
        r = rule("weekdays", 2, weekdays=(1,))
        anchor, first = rc.first_appearance(r, VIE)
        self.assertEqual(first, date(2026, 11, 10))
        self.assertEqual(anchor, date(2026, 11, 9))
        placed = Rule("weekdays", 2, (1,), None, "fixed", anchor)
        self.assertEqual(rc.next_date(placed, first, False), date(2026, 11, 24))

    def test_two_days_every_two_weeks_keeps_this_week(self) -> None:
        # Dicho un miércoles: viernes de esta semana; el martes pasado no cuenta y el siguiente es en 2 semanas.
        r = rule("weekdays", 2, weekdays=(1, 4))
        anchor, first = rc.first_appearance(r, date(2026, 11, 4))
        self.assertEqual(first, VIE)
        placed = Rule("weekdays", 2, (1, 4), None, "fixed", anchor)
        self.assertEqual(rc.next_date(placed, first, False), date(2026, 11, 17))

    def test_every_3_months_on_jan_31(self) -> None:
        r = rule("monthday", 3, month_day=31)
        anchor, first = rc.first_appearance(r, date(2027, 1, 31))
        self.assertEqual(first, date(2027, 1, 31))
        placed = Rule("monthday", 3, (), 31, "fixed", anchor)
        self.assertEqual(rc.after_close(placed, first), date(2027, 4, 30))

    def test_monthday_already_passed_goes_to_next_month(self) -> None:
        r = rule("monthday", 1, month_day=5)
        anchor, first = rc.first_appearance(r, date(2026, 11, 10))
        self.assertEqual(first, date(2026, 12, 5))
        self.assertEqual(anchor, date(2026, 12, 1))

    def test_monthday_every_3_months_passed_this_month(self) -> None:
        r = rule("monthday", 3, month_day=5)
        anchor, first = rc.first_appearance(r, date(2026, 11, 10))
        self.assertEqual(first, date(2026, 12, 5))
        placed = Rule("monthday", 3, (), 5, "fixed", anchor)
        self.assertEqual(rc.after_close(placed, first), date(2027, 3, 5))

    def test_monthday_without_day_uses_today(self) -> None:
        r = rule("monthday", 12, month_day=None)
        anchor, first = rc.first_appearance(r, date(2026, 3, 10))
        self.assertEqual(first, date(2026, 3, 10))

    def test_monthday_today_included(self) -> None:
        anchor, first = rc.first_appearance(rule("monthday", 1, month_day=10), date(2026, 11, 10))
        self.assertEqual(first, date(2026, 11, 10))


class AfterCloseTests(unittest.TestCase):
    def test_completion_days(self) -> None:
        r = rule("days", 5, mode="completion", anchor=LUN)
        self.assertEqual(rc.after_close(r, date(2026, 11, 10)), date(2026, 11, 15))

    def test_completion_weeks(self) -> None:
        r = rule("weeks", 2, mode="completion", anchor=LUN)
        self.assertEqual(rc.after_close(r, date(2026, 11, 10)), date(2026, 11, 24))

    def test_fixed_closed_on_a_series_date(self) -> None:
        r = rule("weekdays", 1, weekdays=(0,), anchor=LUN)
        self.assertEqual(rc.after_close(r, date(2026, 11, 9)), date(2026, 11, 16))

    def test_fixed_closed_late(self) -> None:
        r = rule("weekdays", 1, weekdays=(0,), anchor=LUN)
        self.assertEqual(rc.after_close(r, date(2026, 11, 11)), date(2026, 11, 16))

    def test_fixed_days(self) -> None:
        r = rule("days", 3, anchor=LUN)
        self.assertEqual(rc.after_close(r, LUN + timedelta(days=4)), LUN + timedelta(days=6))

    def test_fixed_weeks(self) -> None:
        r = rule("weeks", 1, anchor=LUN)
        self.assertEqual(rc.after_close(r, date(2026, 11, 4)), date(2026, 11, 9))


class PendingAppearanceTests(unittest.TestCase):
    def pending(self, r: Rule, next_on: date | None, today: date, active: bool = False,
                paused: bool = False, enabled: bool = True) -> date | None:
        return rc.pending_appearance(r, next_on, today, active, paused, enabled)

    def test_no_appearance_cases(self) -> None:
        r = rule("weekdays", 1, weekdays=(0,), anchor=LUN)
        self.assertIsNone(self.pending(r, LUN, LUN, paused=True))
        self.assertIsNone(self.pending(r, LUN, LUN, enabled=False))
        self.assertIsNone(self.pending(r, LUN, LUN, active=True))
        self.assertIsNone(self.pending(r, None, LUN))
        self.assertIsNone(self.pending(r, date(2026, 11, 9), LUN))

    def test_fixed_today(self) -> None:
        r = rule("weekdays", 1, weekdays=(0,), anchor=LUN)
        self.assertEqual(self.pending(r, LUN, LUN), LUN)

    def test_fixed_several_past_dates_gives_the_latest(self) -> None:
        r = rule("weekdays", 1, weekdays=(0,), anchor=LUN)
        self.assertEqual(self.pending(r, LUN, date(2026, 11, 25)), date(2026, 11, 23))

    def test_completion_gives_the_date_it_was_due(self) -> None:
        r = rule("days", 5, mode="completion", anchor=LUN)
        self.assertEqual(self.pending(r, date(2026, 11, 10), date(2026, 11, 25)), date(2026, 11, 10))

    def test_completion_due_today(self) -> None:
        r = rule("days", 5, mode="completion", anchor=LUN)
        self.assertEqual(self.pending(r, MAR, MAR), MAR)


class ResumeTests(unittest.TestCase):
    def test_fixed_without_active_takes_first_date_from_today_included(self) -> None:
        r = rule("weekdays", 1, weekdays=(0,), anchor=LUN)
        self.assertEqual(rc.on_resume(r, date(2026, 11, 9), date(2026, 12, 1), False), date(2026, 12, 7))
        self.assertEqual(rc.on_resume(r, date(2026, 11, 9), date(2026, 12, 7), False), date(2026, 12, 7))

    def test_fixed_with_active_keeps_next_on(self) -> None:
        r = rule("weekdays", 1, weekdays=(0,), anchor=LUN)
        self.assertIsNone(rc.on_resume(r, None, date(2026, 11, 4), True))
        self.assertEqual(rc.on_resume(r, date(2026, 11, 9), date(2026, 11, 4), True), date(2026, 11, 9))

    def test_completion_future_date_stays(self) -> None:
        r = rule("days", 5, mode="completion", anchor=LUN)
        self.assertEqual(rc.on_resume(r, date(2026, 11, 20), date(2026, 11, 15), False), date(2026, 11, 20))

    def test_completion_past_date_becomes_today(self) -> None:
        r = rule("days", 5, mode="completion", anchor=LUN)
        self.assertEqual(rc.on_resume(r, date(2026, 11, 10), date(2026, 11, 15), False), date(2026, 11, 15))

    def test_completion_without_next_on_is_none(self) -> None:
        r = rule("days", 5, mode="completion", anchor=LUN)
        self.assertIsNone(rc.on_resume(r, None, date(2026, 11, 15), True))

    def test_upcoming(self) -> None:
        r = rule("weekdays", 1, weekdays=(0,), anchor=LUN)
        self.assertEqual(rc.upcoming(r, date(2026, 11, 4)), date(2026, 11, 9))
        self.assertEqual(rc.upcoming(r, LUN), date(2026, 11, 9))


class EditTests(unittest.TestCase):
    def test_without_copies_counts_from_today(self) -> None:
        r = rule("weekdays", 1, weekdays=(0,))
        self.assertEqual(rc.on_edit(r, None, None, False, False, LUN), (LUN, LUN))
        self.assertEqual(rc.on_edit(r, None, None, False, False, MAR), (date(2026, 11, 9), date(2026, 11, 9)))

    def test_completion_changes_interval_from_last_closed(self) -> None:
        r = rule("days", 7, mode="completion")
        # Última copia del 5 al 10, completada el 10; hoy es el 12: 10 + 7 = 17 (futuro).
        anchor, next_on = rc.on_edit(r, date(2026, 11, 5), date(2026, 11, 10), False, True, date(2026, 11, 12))
        self.assertEqual(next_on, date(2026, 11, 17))
        self.assertEqual(anchor, date(2026, 11, 5))

    def test_completion_recalculated_date_already_passed_is_today(self) -> None:
        r = rule("days", 7, mode="completion")
        # RF-70: completada el 10, hoy el 20: 17 ya pasó, aparece hoy.
        _, next_on = rc.on_edit(r, date(2026, 11, 5), date(2026, 11, 10), False, True, date(2026, 11, 20))
        self.assertEqual(next_on, date(2026, 11, 20))

    def test_completion_weeks(self) -> None:
        r = rule("weeks", 2, mode="completion")
        _, next_on = rc.on_edit(r, date(2026, 11, 5), date(2026, 11, 10), False, True, date(2026, 11, 12))
        self.assertEqual(next_on, date(2026, 11, 24))

    def test_with_active_copy_next_on_is_none(self) -> None:
        r = rule("days", 7, mode="completion")
        _, next_on = rc.on_edit(r, date(2026, 11, 5), date(2026, 11, 1), True, True, date(2026, 11, 20))
        self.assertIsNone(next_on)
        r2 = rule("weekdays", 1, weekdays=(0,))
        anchor, next_on2 = rc.on_edit(r2, date(2026, 11, 5), None, True, True, date(2026, 11, 20))
        self.assertIsNone(next_on2)
        self.assertEqual(anchor, LUN)

    def test_fixed_days_from_last_copy(self) -> None:
        r = rule("days", 7, mode="fixed")
        anchor, next_on = rc.on_edit(r, date(2026, 11, 10), date(2026, 11, 11), False, True, date(2026, 11, 12))
        self.assertEqual(anchor, date(2026, 11, 10))
        self.assertEqual(next_on, date(2026, 11, 17))

    def test_fixed_recalculated_date_passed_is_today(self) -> None:
        r = rule("days", 7, mode="fixed")
        _, next_on = rc.on_edit(r, date(2026, 11, 10), date(2026, 11, 11), False, True, date(2026, 11, 20))
        self.assertEqual(next_on, date(2026, 11, 20))

    def test_fixed_weekdays_reference_is_week_of_last_copy(self) -> None:
        r = rule("weekdays", 2, weekdays=(0, 3))
        # Última copia el jueves 5 nov; semanas contadas desde esa semana.
        anchor, next_on = rc.on_edit(r, date(2026, 11, 5), date(2026, 11, 5), False, True, date(2026, 11, 6))
        self.assertEqual(anchor, LUN)
        self.assertEqual(next_on, date(2026, 11, 16))

    def test_fixed_monthday_reference_is_month_of_last_copy(self) -> None:
        r = rule("monthday", 2, month_day=20)
        anchor, next_on = rc.on_edit(r, date(2026, 11, 10), date(2026, 11, 10), False, True, date(2026, 11, 11))
        self.assertEqual(anchor, date(2026, 11, 1))
        self.assertEqual(next_on, date(2026, 11, 20))


class InstantsTests(unittest.TestCase):
    def ts(self, d: date, h: int, m: int) -> int:
        return int(datetime(d.year, d.month, d.day, h, m, tzinfo=TZ).timestamp())

    def test_with_time(self) -> None:
        due, all_day, deadline = rc.instants(LUN, time(9, 30), None, TZ)
        self.assertEqual(due, self.ts(LUN, 9, 30))
        self.assertFalse(all_day)
        self.assertIsNone(deadline)

    def test_without_time_is_all_day_at_midnight(self) -> None:
        due, all_day, deadline = rc.instants(LUN, None, None, TZ)
        self.assertEqual(due, self.ts(LUN, 0, 0))
        self.assertTrue(all_day)
        self.assertIsNone(deadline)

    def test_deadline_days_zero_expires_at_end_of_day(self) -> None:
        _, _, deadline = rc.instants(LUN, None, 0, TZ)
        self.assertEqual(deadline, self.ts(LUN, 23, 59))

    def test_deadline_days_n(self) -> None:
        _, _, deadline = rc.instants(LUN, time(8, 0), 3, TZ)
        self.assertEqual(deadline, self.ts(date(2026, 11, 5), 23, 59))

    def test_insist_start_summary_time_when_later_than_creation(self) -> None:
        created = datetime(2026, 11, 2, 0, 5, tzinfo=TZ)
        self.assertEqual(rc.insist_start(LUN, time(7, 30), created, TZ), datetime(2026, 11, 2, 7, 30, tzinfo=TZ))

    def test_insist_start_creation_when_later(self) -> None:
        created = datetime(2026, 11, 2, 18, 0, tzinfo=TZ)
        self.assertEqual(rc.insist_start(LUN, time(7, 30), created, TZ), created)


# --- Textos y frases (T7) -----------------------------------------------------------------------

class TextTests(unittest.TestCase):
    def test_interval_text(self) -> None:
        cases = [
            (rule("days", 1, mode="completion"), "cada día"),
            (rule("days", 5, mode="completion"), "cada 5 días"),
            (rule("weeks", 1, mode="completion"), "cada semana"),
            (rule("weeks", 2, mode="completion"), "cada 2 semanas"),
            (rule("weekdays", 1, weekdays=(0, 3)), "lunes y jueves"),
            (rule("weekdays", 1, weekdays=(0,)), "cada lunes"),
            (rule("weekdays", 1, weekdays=(0, 1, 2, 3, 4)), "de lunes a viernes"),
            (rule("weekdays", 1, weekdays=(5, 6)), "sábado y domingo"),
            (rule("weekdays", 1, weekdays=(0, 2, 4)), "lunes, miércoles y viernes"),
            (rule("weekdays", 2, weekdays=(1,)), "martes cada 2 semanas"),
            (rule("monthday", 1, month_day=1), "el 1 de cada mes"),
            (rule("monthday", 3, month_day=15), "el 15 cada 3 meses"),
            (rule("monthday", 12, month_day=10), "el 10 cada 12 meses"),
        ]
        for r, expected in cases:
            self.assertEqual(rc.interval_text(r), expected)

    def test_mode_text(self) -> None:
        self.assertEqual(rc.mode_text(rule("days", 5, mode="completion")), "desde que se completa")
        self.assertEqual(rc.mode_text(rule("days", 5, mode="fixed")), "fecha fija")
        self.assertEqual(rc.mode_text(rule("weekdays", 1, weekdays=(0,), mode="completion")), "fecha fija")

    def test_short_day(self) -> None:
        self.assertEqual(rc.short_day(date(2026, 11, 12)), "jue 12 nov")
        self.assertEqual(rc.short_day(date(2026, 11, 2)), "lun 2 nov")

    def test_state_text(self) -> None:
        hoy = date(2026, 11, 3)
        fixed = rule("days", 7, mode="fixed", anchor=LUN)
        done = rule("days", 5, mode="completion", anchor=LUN)
        weeks = rule("weeks", 2, mode="completion", anchor=LUN)
        self.assertEqual(rc.state_text(fixed, True, None, None, hoy), "En pausa")
        self.assertEqual(rc.state_text(fixed, True, date(2026, 11, 9), date(2026, 11, 2), hoy), "En pausa")
        self.assertEqual(rc.state_text(done, False, date(2026, 11, 12), None, hoy), "Vuelve el jue 12 nov")
        self.assertEqual(rc.state_text(fixed, False, None, LUN, hoy), "Activa desde lun 2 nov · vuelve el lun 9 nov")
        self.assertEqual(rc.state_text(done, False, None, LUN, hoy),
                         "Activa desde lun 2 nov · vuelve 5 días después de completarla")
        self.assertEqual(rc.state_text(rule("days", 1, mode="completion"), False, None, LUN, hoy),
                         "Activa desde lun 2 nov · vuelve 1 día después de completarla")
        self.assertEqual(rc.state_text(weeks, False, None, LUN, hoy),
                         "Activa desde lun 2 nov · vuelve 2 semanas después de completarla")
        self.assertEqual(rc.state_text(rule("weeks", 1, mode="completion"), False, None, LUN, hoy),
                         "Activa desde lun 2 nov · vuelve 1 semana después de completarla")


class ParseTests(unittest.TestCase):
    def parsed(self, text: str) -> rc.Parsed:
        result = rc.parse(text)
        self.assertIsInstance(result, rc.Parsed, f"{text!r} -> {result!r}")
        assert isinstance(result, rc.Parsed)
        return result

    def test_days_weeks_months(self) -> None:
        p = self.parsed("cada 5 días regar las plantas")
        self.assertEqual((p.kind, p.every, p.mode), ("days", 5, "completion"))
        p = self.parsed("Cada 2 semanas lavar el coche")
        self.assertEqual((p.kind, p.every, p.mode), ("weeks", 2, "completion"))
        p = self.parsed("cada semana revisar el correo")
        self.assertEqual((p.kind, p.every), ("weeks", 1))
        p = self.parsed("el 1 de cada mes revisar el extintor")
        self.assertEqual((p.kind, p.every, p.month_day, p.mode), ("monthday", 1, 1, "fixed"))
        p = self.parsed("el 15 de cada 3 meses pagar el seguro")
        self.assertEqual((p.kind, p.every, p.month_day), ("monthday", 3, 15))
        p = self.parsed("cada mes pagar la renta")
        self.assertEqual((p.kind, p.every, p.month_day), ("monthday", 1, None))
        p = self.parsed("cada 3 meses cambiar el filtro")
        self.assertEqual((p.kind, p.every, p.month_day), ("monthday", 3, None))

    def test_weekdays(self) -> None:
        p = self.parsed("cada lunes sacar la basura")
        self.assertEqual((p.kind, p.every, p.weekdays, p.mode), ("weekdays", 1, (0,), "fixed"))
        p = self.parsed("cada lunes y jueves a las 9 sacar la basura")
        self.assertEqual(p.weekdays, (0, 3))
        p = self.parsed("los martes, jueves y sábado ir al gimnasio")
        self.assertEqual(p.weekdays, (1, 3, 5))
        p = self.parsed("cada 2 semanas los martes cambiar sábanas")
        self.assertEqual((p.kind, p.every, p.weekdays), ("weekdays", 2, (1,)))
        p = self.parsed("todos los miércoles llamar a mamá")
        self.assertEqual(p.weekdays, (2,))

    def test_equivalences(self) -> None:
        p = self.parsed("cada año renovar el seguro")
        self.assertEqual((p.kind, p.every, p.month_day), ("monthday", 12, None))
        p = self.parsed("cada quincena pagar la tarjeta")
        self.assertEqual((p.kind, p.every), ("weeks", 2))
        p = self.parsed("cada dos días regar")
        self.assertEqual((p.kind, p.every), ("days", 2))
        for text in ("todos los días tomar la medicina", "cada día estirar"):
            p = self.parsed(text)
            self.assertEqual((p.kind, p.every), ("days", 1))
        for text in ("entre semana ir a correr", "de lunes a viernes ir a correr"):
            p = self.parsed(text)
            self.assertEqual((p.kind, p.weekdays), ("weekdays", (0, 1, 2, 3, 4)))
        p = self.parsed("los fines de semana limpiar la casa")
        self.assertEqual(p.weekdays, (5, 6))
        p = self.parsed("martes por medio sacar la basura")
        self.assertEqual((p.kind, p.every, p.weekdays), ("weekdays", 2, (1,)))

    def test_mode_default_and_forced(self) -> None:
        self.assertEqual(self.parsed("cada 5 días regar").mode, "completion")
        for text in ("cada 5 días regar desde que la haga", "cada 5 días regar desde que lo complete"):
            self.assertEqual(self.parsed(text).mode, "completion")
        for text in ("cada 5 días regar aunque se me pase", "cada 5 días regar con fecha fija"):
            self.assertEqual(self.parsed(text).mode, "fixed")
        self.assertEqual(self.parsed("cada semana regar aunque se me pase").mode, "fixed")
        # En días de la semana y día del mes siempre es fecha fija.
        self.assertEqual(self.parsed("cada lunes sacar la basura desde que la haga").mode, "fixed")
        self.assertEqual(self.parsed("el 5 de cada mes pagar la luz desde que la haga").mode, "fixed")

    def test_relative_deadline(self) -> None:
        self.assertIsNone(self.parsed("cada 5 días regar").deadline_days)
        self.assertEqual(self.parsed("cada 5 días regar, vence 2 días después de aparecer").deadline_days, 2)
        self.assertEqual(self.parsed("cada 5 días regar vence 1 día después").deadline_days, 1)
        self.assertEqual(self.parsed("cada 5 días regar vence el mismo día").deadline_days, 0)
        self.assertEqual(self.parsed("cada 5 días regar vence 30 días después").deadline_days, 30)

    def test_span_covers_periodicity(self) -> None:
        text = "Cada 5 días regar las plantas"
        p = self.parsed(text)
        self.assertEqual(text[p.span[0]:p.span[1]].lower(), "cada 5 días")
        text = "cada 2 semanas los martes cambiar sábanas"
        p = self.parsed(text)
        self.assertEqual(text[p.span[0]:p.span[1]], "cada 2 semanas los martes")

    def test_limits_accepted(self) -> None:
        self.assertEqual(self.parsed("cada 365 días x").every, 365)
        self.assertEqual(self.parsed("cada 52 semanas x").every, 52)
        self.assertEqual(self.parsed("cada 12 meses x").every, 12)
        self.assertEqual(self.parsed("el 31 de cada mes x").month_day, 31)
        self.assertEqual(self.parsed("el 1 de cada mes x").month_day, 1)
        self.assertEqual(self.parsed("cada 52 semanas los lunes x").every, 52)

    def test_limits_rejected(self) -> None:
        for text in ("cada 400 días regar", "cada 0 días regar", "cada 60 semanas regar", "cada 13 meses pagar",
                     "el 35 de cada mes pagar", "el 0 de cada mes pagar", "cada 60 semanas los lunes sacar",
                     "cada 2 años renovar", "cada 0 semanas los martes regar",
                     "martes cada 0 semanas regar", "el 5 de cada 0 meses pagar"):
            result = rc.parse(text)
            self.assertIsInstance(result, rc.RuleProblem, text)
            self.assertIn("No creé nada", result.text)
            self.assertIn("1 a 365 días", result.text)
            self.assertIn("«cada lunes sacar la basura»", result.text)
        result = rc.parse("cada 5 días regar vence 31 días después")
        self.assertIsInstance(result, rc.RuleProblem)
        self.assertIn("0 a 30 días después de aparecer", result.text)
        self.assertNotIn("1 a 365", result.text)

    def test_two_times_a_week(self) -> None:
        self.assertIsInstance(rc.parse("dos veces por semana ir al gimnasio"), rc.AskDays)
        self.assertIsInstance(rc.parse("2 veces a la semana ir al gimnasio"), rc.AskDays)
        p = self.parsed("dos veces por semana, martes y viernes, ir al gimnasio")
        self.assertEqual(p.weekdays, (1, 4))

    def test_no_periodicity(self) -> None:
        for text in ("cada 30 minutos revisar el horno", "cada hora tomar agua", "cada 2 horas estirar",
                     "recuérdame mañana llamar al banco", "el lunes tengo cita", "cada media hora levantarme",
                     "hola"):
            self.assertIsNone(rc.parse(text), text)

    def test_daily_with_insist(self) -> None:
        p = self.parsed("todos los días a las 8 tomar la medicina y repítemelo cada 30 minutos")
        self.assertEqual((p.kind, p.every), ("days", 1))


class AnswerTests(unittest.TestCase):
    def test_answer_kind_cancel(self) -> None:
        for text in ("solo esta vez", "Solo esta vez.", "esta vez", "solo esta", "una vez"):
            self.assertEqual(rc.answer_kind(text, "cancel"), "once", text)
        for text in ("para siempre", "Siempre", "toda la serie", "ya no"):
            self.assertEqual(rc.answer_kind(text, "cancel"), "forever", text)
        for text in ("no sé", "mañana", "recuérdame comprar pan", "solo esta vez, no para siempre"):
            self.assertIsNone(rc.answer_kind(text, "cancel"), text)

    def test_answer_kind_edit(self) -> None:
        self.assertEqual(rc.answer_kind("solo esta vez", "edit"), "once")
        for text in ("también las próximas", "las próximas", "todas"):
            self.assertEqual(rc.answer_kind(text, "edit"), "forward", text)
        for text in ("para siempre", "qué hora es", ""):
            self.assertIsNone(rc.answer_kind(text, "edit"), text)

    def test_days_answer(self) -> None:
        self.assertEqual(rc.days_answer("martes y viernes"), (1, 4))
        self.assertEqual(rc.days_answer("Los lunes, miércoles y viernes."), (0, 2, 4))
        self.assertEqual(rc.days_answer("de lunes a viernes"), (0, 1, 2, 3, 4))
        self.assertEqual(rc.days_answer("sábado"), (5,))
        self.assertEqual(rc.days_answer("el domingo y el lunes"), (0, 6))
        for text in ("", "no sé", "recuérdame mañana lunes llamar al banco", "solo esta vez"):
            self.assertIsNone(rc.days_answer(text), text)


class FormTests(unittest.TestCase):
    def payload(self, **changes: object) -> dict:
        data: dict = {"title": "Regar las plantas", "kind": "days", "every": 5}
        data.update(changes)
        return data

    def error(self, **changes: object) -> rc.FormError:
        with self.assertRaises(rc.FormError) as ctx:
            rc.rule_from_form(self.payload(**changes))
        return ctx.exception

    def test_defaults(self) -> None:
        form = rc.rule_from_form(self.payload())
        self.assertEqual((form.title, form.category, form.urgency), ("Regar las plantas", "personal", "media"))
        self.assertEqual((form.kind, form.every, form.mode), ("days", 5, "completion"))
        self.assertEqual((form.weekdays, form.month_day, form.remind_at, form.deadline_days), ((), None, None, None))
        self.assertEqual((form.steps, form.repeat_minutes), ((), None))

    def test_full(self) -> None:
        form = rc.rule_from_form({
            "title": " Sacar la basura ", "category": " casa ", "urgency": "alta", "steps": ["a", " ", "b"],
            "kind": "weekdays", "every": "2", "weekdays": [3, "0", 3], "mode": "fixed", "remind_at": "08:30",
            "deadline_days": "2", "repeat_minutes": 30})
        self.assertEqual((form.title, form.category, form.urgency), ("Sacar la basura", "casa", "alta"))
        self.assertEqual((form.steps, form.kind, form.every, form.weekdays), (("a", "b"), "weekdays", 2, (0, 3)))
        self.assertEqual((form.mode, form.remind_at, form.deadline_days, form.repeat_minutes),
                         ("fixed", time(8, 30), 2, 30))
        month = rc.rule_from_form(self.payload(kind="monthday", every=3, month_day="15"))
        self.assertEqual((month.month_day, month.mode), (15, "fixed"))

    def test_empty_optionals(self) -> None:
        form = rc.rule_from_form(self.payload(category="", urgency="", remind_at="", deadline_days="",
                                              repeat_minutes="", mode="", steps=None))
        self.assertEqual((form.category, form.urgency, form.remind_at, form.deadline_days),
                         ("personal", "media", None, None))

    def test_required(self) -> None:
        self.assertEqual(self.error(title="  ").field, "title")
        self.assertEqual(self.error(title=None).field, "title")
        self.assertEqual(self.error(kind="").field, "kind")
        self.assertEqual(self.error(kind="otro").field, "kind")
        self.assertEqual(self.error(every="").field, "every")
        self.assertEqual(self.error(every=None).field, "every")
        self.assertEqual(self.error(kind="weekdays", weekdays=[]).field, "weekdays")
        self.assertEqual(self.error(kind="weekdays", weekdays=[9]).field, "weekdays")
        self.assertEqual(self.error(kind="monthday", month_day=None).field, "month_day")
        for error in (self.error(title=""), self.error(every=0)):
            self.assertTrue(error.args[0])
            self.assertIsInstance(error, ValueError)

    def test_limits(self) -> None:
        for kind, low, high in (("days", 1, 365), ("weeks", 1, 52), ("monthday", 1, 12)):
            extra = {"month_day": 5} if kind == "monthday" else {}
            rc.rule_from_form(self.payload(kind=kind, every=low, **extra))
            rc.rule_from_form(self.payload(kind=kind, every=high, **extra))
            self.assertEqual(self.error(kind=kind, every=low - 1, **extra).field, "every")
            self.assertEqual(self.error(kind=kind, every=high + 1, **extra).field, "every")
        self.assertIn("1 a 365", self.error(every=400).args[0])
        self.assertEqual(self.error(kind="weekdays", weekdays=[1], every=53).field, "every")
        rc.rule_from_form(self.payload(kind="weekdays", weekdays=[1], every=52))
        self.assertEqual(self.error(kind="monthday", every=1, month_day=0).field, "month_day")
        self.assertEqual(self.error(kind="monthday", every=1, month_day=32).field, "month_day")
        rc.rule_from_form(self.payload(kind="monthday", every=1, month_day=31))
        self.assertEqual(rc.rule_from_form(self.payload(deadline_days=0)).deadline_days, 0)
        self.assertEqual(rc.rule_from_form(self.payload(deadline_days=30)).deadline_days, 30)
        self.assertEqual(self.error(deadline_days=31).field, "deadline_days")
        self.assertEqual(self.error(deadline_days=-1).field, "deadline_days")
        self.assertEqual(self.error(deadline_days="x").field, "deadline_days")
        self.assertEqual(self.error(every="x").field, "every")

    def test_mode_rules(self) -> None:
        self.assertEqual(rc.rule_from_form(self.payload(kind="weeks", every=2, mode="completion")).mode, "completion")
        self.assertEqual(rc.rule_from_form(self.payload(mode="fixed")).mode, "fixed")
        self.assertEqual(self.error(kind="weekdays", weekdays=[1], mode="completion").field, "mode")
        self.assertEqual(self.error(kind="monthday", month_day=5, mode="completion").field, "mode")
        self.assertEqual(self.error(mode="raro").field, "mode")

    def test_other_fields(self) -> None:
        self.assertEqual(self.error(urgency="rara").field, "urgency")
        self.assertEqual(self.error(remind_at="25:00").field, "remind_at")
        self.assertEqual(self.error(remind_at="abc").field, "remind_at")
        self.assertEqual(self.error(repeat_minutes="x").field, "repeat_minutes")
        self.assertEqual(self.error(steps=[f"p{i}" for i in range(16)]).field, "steps")
        self.assertEqual(rc.rule_from_form(self.payload(repeat_minutes=1)).repeat_minutes, 5)
        self.assertIsNone(rc.rule_from_form(self.payload(repeat_minutes=0)).repeat_minutes)


if __name__ == "__main__":
    unittest.main()
