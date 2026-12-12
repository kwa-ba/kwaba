from datetime import date, time

import pytest

from apps.agenda.domain import dated_week as dw
from apps.agenda.domain.entities import BLOCK, EXTRA, AvailabilityException

from .test_rules import make_agenda

MONDAY = date(2026, 12, 14)
FRIDAY = date(2026, 12, 18)
SATURDAY = date(2026, 12, 19)


class TestWeekDays:
    def test_a_week_is_the_seven_days_from_monday(self):
        assert dw.week_days(MONDAY) == [date(2026, 12, d) for d in range(14, 21)]

    def test_a_week_starts_on_a_monday(self):
        with pytest.raises(dw.InvalidRule):
            dw.week_days(FRIDAY)


class TestDatedWeek:
    def test_each_day_shows_its_real_slots(self):
        agenda = make_agenda(exceptions=[AvailabilityException(day=FRIDAY, kind=BLOCK, start=time(12), end=time(14))])
        week = dw.dated_week(agenda, MONDAY, today=date(2026, 12, 16))
        friday = week[4]
        assert friday.slots == [(time(8), time(12)), (time(14), time(18))]
        assert friday.custom is True
        assert week[0].custom is False and week[0].past is True
        assert week[5].slots == []


class TestExceptionsFor:
    def test_the_weekly_slots_need_no_exception(self):
        assert dw.exceptions_for(make_agenda(), FRIDAY, [(time(8), time(18))]) == []

    def test_no_slot_blocks_the_whole_day(self):
        assert dw.exceptions_for(make_agenda(), FRIDAY, []) == [AvailabilityException(day=FRIDAY, kind=BLOCK)]

    def test_other_slots_replace_the_day(self):
        found = dw.exceptions_for(make_agenda(), SATURDAY, [(time(14), time(17)), (time(9), time(12))])
        assert found == [
            AvailabilityException(day=SATURDAY, kind=BLOCK),
            AvailabilityException(day=SATURDAY, kind=EXTRA, start=time(9), end=time(12)),
            AvailabilityException(day=SATURDAY, kind=EXTRA, start=time(14), end=time(17)),
        ]

    def test_overlapping_slots_are_merged(self):
        found = dw.exceptions_for(make_agenda(), SATURDAY, [(time(9), time(12)), (time(11), time(13))])
        assert found[1:] == [AvailabilityException(day=SATURDAY, kind=EXTRA, start=time(9), end=time(13))]

    def test_a_slot_ends_after_its_start(self):
        with pytest.raises(dw.InvalidRule):
            dw.exceptions_for(make_agenda(), SATURDAY, [(time(12), time(9))])


class TestCheckDays:
    def test_days_belong_to_the_week_and_are_not_past(self):
        dw.check_days(MONDAY, [FRIDAY], today=date(2026, 12, 16))
        with pytest.raises(dw.InvalidRule):
            dw.check_days(MONDAY, [date(2026, 12, 21)], today=date(2026, 12, 16))
        with pytest.raises(dw.InvalidRule):
            dw.check_days(MONDAY, [MONDAY], today=date(2026, 12, 16))
