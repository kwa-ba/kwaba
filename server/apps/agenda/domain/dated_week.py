"""Availability of a dated week (ADR-066): what each day really offers, and the exceptions that make a day offer
exactly the slots the agent wants. Nothing new is stored: a dated week is the weekly slots plus exceptions."""
from dataclasses import dataclass
from datetime import date, time, timedelta

from .entities import BLOCK, EXTRA, Agenda, AvailabilityException
from .exceptions import InvalidRule
from .rules import merge_intervals, day_windows

Slot = tuple[time, time]


@dataclass(frozen=True)
class DatedDay:
    day: date
    slots: list[Slot]
    # The day does not follow the weekly slots: an exception changes it
    custom: bool
    past: bool


def week_days(monday: date) -> list[date]:
    if monday.weekday() != 0:
        raise InvalidRule("Une semaine commence un lundi.")
    return [monday + timedelta(days=i) for i in range(7)]


def weekly_slots_of(agenda: Agenda, day: date) -> list[Slot]:
    return clean_slots([(s.start, s.end) for s in agenda.weekly_slots if s.weekday == day.weekday()])


def slots_of(agenda: Agenda, day: date) -> list[Slot]:
    return [(a.time(), b.time()) for a, b in day_windows(agenda, day)]


def dated_week(agenda: Agenda, monday: date, today: date) -> list[DatedDay]:
    return [DatedDay(day=day, slots=slots_of(agenda, day), custom=any(e.day == day for e in agenda.exceptions),
                     past=day < today)
            for day in week_days(monday)]


def clean_slots(slots: list[Slot]) -> list[Slot]:
    """Sorted, overlapping or touching slots merged; a slot that does not end after its start is refused."""
    for start, end in slots:
        if start >= end:
            raise InvalidRule("Une plage doit finir après son début.")
    return merge_intervals(slots)


def exceptions_for(agenda: Agenda, day: date, wanted: list[Slot]) -> list[AvailabilityException]:
    """What makes `day` offer exactly `wanted`: nothing when it is the weekly slots, else the whole day blocked, then
    one addition per slot."""
    wanted = clean_slots(wanted)
    if wanted == weekly_slots_of(agenda, day):
        return []
    return [AvailabilityException(day=day, kind=BLOCK),
            *(AvailabilityException(day=day, kind=EXTRA, start=start, end=end) for start, end in wanted)]


def check_days(monday: date, days: list[date], today: date) -> None:
    week = set(week_days(monday))
    for day in days:
        if day not in week:
            raise InvalidRule("Ce jour n'est pas dans la semaine.")
        if day < today:
            raise InvalidRule("Cette date est passée.")
