import math
import unicodedata
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta

from .entities import BLOCK, EXTRA, Agenda, Appointment, Target, WeeklySlot
from .exceptions import DailyLimitReached, InvalidRule, SlotUnavailable
from shared.language.api import t


@dataclass(frozen=True)
class Rules:
    visit_duration: timedelta = timedelta(minutes=60)
    extra_listing: timedelta = timedelta(minutes=20)
    max_listings: int = 5
    margin: timedelta = timedelta(minutes=30)
    max_per_day: int = 4
    per_day_ceiling: int = 10
    notice: timedelta = timedelta(hours=24)
    horizon: timedelta = timedelta(days=14)
    step: timedelta = timedelta(minutes=30)
    same_site_distance_m: int = 200


def normalize_city(city: str) -> str:
    without_accents = ''.join(c for c in unicodedata.normalize('NFKD', city) if not unicodedata.combining(c))
    return ' '.join(without_accents.casefold().replace('-', ' ').split())


def clean_cities(cities: list[str]) -> list[str]:
    """Spaces tidied, each city once (accents and case aside), 100 characters at most."""
    clean: list[str] = []
    for city in cities:
        city = ' '.join(city.split())
        if city and normalize_city(city) not in {normalize_city(c) for c in clean}:
            clean.append(city[:100])
    return clean


def merge_city_counts(rows: list[tuple[str, int, int]]) -> list[tuple[str, int]]:
    """Cities typed by hosts, as (city, listings, waiting): the same city once whatever its accents or case, under the
    spelling of most listings (a capital first on a tie), the most waiting listings first."""
    groups: dict[str, list[tuple[str, int, int]]] = {}
    for row in rows:
        groups.setdefault(normalize_city(row[0]), []).append(row)
    merged = []
    for spellings in groups.values():
        name = max(spellings, key=lambda s: (s[1], s[0][:1].isupper()))[0]
        merged.append((name, sum(s[2] for s in spellings)))
    return sorted(merged, key=lambda item: (-item[1], normalize_city(item[0])))


def covers(agenda: Agenda, city: str) -> bool:
    wanted = normalize_city(city)
    return bool(wanted) and any(normalize_city(c) == wanted for c in agenda.cities)


def duration(listing_count: int, rules: Rules, extra_minutes: int = 0) -> timedelta:
    """Visit of these listings, plus the minutes the products ask for (offers to check on site, ADR-060)."""
    if listing_count < 1:
        raise InvalidRule(t('agenda.choose_a_listing'))
    if listing_count > rules.max_listings:
        raise InvalidRule(t('agenda.max_grouped_listings', count=rules.max_listings))
    return rules.visit_duration + (listing_count - 1) * rules.extra_listing + timedelta(minutes=max(extra_minutes, 0))


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def check_same_site(targets: list[Target], rules: Rules) -> None:
    if len(targets) <= 1:
        return
    if len({t.id for t in targets}) != len(targets):
        raise InvalidRule(t('agenda.listing_twice'))
    if any(t.latitude is None or t.longitude is None for t in targets):
        raise InvalidRule(t('agenda.grouped_need_position'))
    positions = [(float(t.latitude), float(t.longitude)) for t in targets]
    for i, a in enumerate(positions):
        for b in positions[i + 1:]:
            if distance_m(a, b) > rules.same_site_distance_m:
                raise InvalidRule(
                    t('agenda.not_same_site', meters=rules.same_site_distance_m))


def check_weekly_slots(slots: list[WeeklySlot]) -> None:
    for slot in slots:
        if not 0 <= slot.weekday <= 6:
            raise InvalidRule("Jour de la semaine inconnu.")
        if slot.start >= slot.end:
            raise InvalidRule("Une plage doit finir après son début.")


def _subtract(intervals, start, end):
    result = []
    for a, b in intervals:
        if end <= a or b <= start:
            result.append((a, b))
            continue
        if a < start:
            result.append((a, start))
        if end < b:
            result.append((end, b))
    return result


def merge_intervals(intervals):
    merged = []
    for a, b in sorted(intervals):
        if merged and a <= merged[-1][1]:
            merged[-1] = (merged[-1][0], max(merged[-1][1], b))
        else:
            merged.append((a, b))
    return merged


def day_windows(agenda: Agenda, day: date) -> list[tuple[datetime, datetime]]:
    tz = agenda.tz

    def at(hour: time) -> datetime:
        return datetime.combine(day, hour, tzinfo=tz)

    intervals = [(at(s.start), at(s.end)) for s in agenda.weekly_slots if s.weekday == day.weekday()]
    of_the_day = [e for e in agenda.exceptions if e.day == day]
    for e in of_the_day:
        if e.kind != BLOCK:
            continue
        if e.start is None or e.end is None:
            intervals = []
        else:
            intervals = _subtract(intervals, at(e.start), at(e.end))
    intervals += [(at(e.start), at(e.end)) for e in of_the_day
                  if e.kind == EXTRA and e.start is not None and e.end is not None]
    return merge_intervals(intervals)


def local_day(agenda: Agenda, moment: datetime) -> date:
    return moment.astimezone(agenda.tz).date()


def day_limit(agenda: Agenda, day: date, rules: Rules) -> int:
    return agenda.day_limits.get(day, rules.max_per_day)


def visits_on_day(agenda: Agenda, appointments: list[Appointment], day: date, exclude=None) -> int:
    return sum(1 for a in appointments if a.active and a.id != exclude and local_day(agenda, a.start) == day)


def _overlaps(a0, a1, b0, b1) -> bool:
    return a0 < b1 and b0 < a1


def _check_occupancy(agenda, appointments, start, length, rules, exclude) -> None:
    blocked_until = start + length + rules.margin
    for a in appointments:
        if a.active and a.id != exclude and _overlaps(start, blocked_until, a.start, a.blocked_until):
            raise SlotUnavailable(t('agenda.slot_just_taken'))
    day = local_day(agenda, start)
    if visits_on_day(agenda, appointments, day, exclude) >= day_limit(agenda, day, rules):
        raise DailyLimitReached(t('agenda.daily_limit'))


def fits_windows(agenda: Agenda, start: datetime, length: timedelta) -> bool:
    end = start + length
    return any(a <= start and end <= b for a, b in day_windows(agenda, local_day(agenda, start)))


def check(agenda: Agenda, appointments: list[Appointment], start: datetime, length: timedelta, *, now: datetime,
          rules: Rules, check_availability: bool = True, exclude=None) -> None:
    if check_availability:
        if start < now + rules.notice:
            raise SlotUnavailable(t('agenda.book_24h_ahead'))
        if start > now + rules.horizon:
            raise SlotUnavailable(t('agenda.book_within_14_days'))
        if not fits_windows(agenda, start, length):
            raise SlotUnavailable(t('agenda.slot_unavailable'))
    _check_occupancy(agenda, appointments, start, length, rules, exclude)


def free_slots(agenda: Agenda, appointments: list[Appointment], length: timedelta, *, now: datetime, rules: Rules,
               exclude=None) -> list[datetime]:
    first, last = now + rules.notice, now + rules.horizon
    day, last_day = local_day(agenda, first), local_day(agenda, last)
    found = []
    while day <= last_day:
        for a, b in day_windows(agenda, day):
            moment = a
            while moment + length <= b:
                if first <= moment <= last:
                    try:
                        _check_occupancy(agenda, appointments, moment, length, rules, exclude)
                        found.append(moment)
                    except (SlotUnavailable, DailyLimitReached):
                        pass
                moment += rules.step
        day += timedelta(days=1)
    return found


def has_availability(agenda: Agenda, now: datetime, rules: Rules) -> bool:
    day = local_day(agenda, now)
    for i in range(rules.horizon.days + 1):
        if any(b > now for _, b in day_windows(agenda, day + timedelta(days=i))):
            return True
    return False


def choose(candidates: list[tuple[Agenda, list[Appointment]]], start: datetime) -> Agenda:
    def key(candidate):
        agenda, appointments = candidate
        return (visits_on_day(agenda, appointments, local_day(agenda, start)),
                sum(1 for a in appointments if a.active), str(agenda.agent_id))

    return min(candidates, key=key)[0]
