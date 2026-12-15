"""Occupational sick pay: how much of a person's sickness is on full pay,
how much on half pay, and from when neither is left, so that only
statutory sick pay applies. Nothing here is an amount of money, statutory
sick pay itself is not worked out (the payroll bureau does that), and
nothing is stored: every figure is worked out from the sickness entries
and the scheme each time it is asked for.

The scheme is the contract's, kept in Practice HR and copied here with it:
so many months on full pay, then so many on half pay, by complete years of
service, counted from Practice HR's continuous service date. A month is a twelfth of a year of the person's working week (52
weeks ÷ 12), so two months for someone on 30 hours a week is 260 hours.

Sickness is counted over a rolling 12 months. Each working day off sick is
taken in date order: it is on full pay while the full pay used in the 12
months before it is less than the scheme gives on that day, then on half
pay on the same test, and after that on neither. Time is counted in hours,
as leave is, so a part day uses only what was missed; days are shown by
dividing by the person's average working day."""

from dataclasses import dataclass
from datetime import timedelta
from decimal import Decimal

from django.utils import timezone

from leave.models import Booking
from leave.services import costing, entitlement, hours
from leave.services.sickness import _months_back
from people.models import Contract
from people.services import contracts, patterns

MONTH_IN_WEEKS = Decimal(52) / Decimal(12)
WINDOW_MONTHS = 12
GP_DAY_SESSIONS = 2


@dataclass
class Share:
    """One day's sickness and the pay it falls on, in seconds."""
    day: object
    booking_id: int
    seconds: int
    full: int
    half: int

    @property
    def none(self):
        return self.seconds - self.full - self.half


def tracked(person):
    """Whether any of the person's contracts carries a scheme."""
    return any(c.sick_pay for c in person.contracts.all())


def _contract(held, day):
    """The contract whose scheme applies on the day: one in force, else the
    latest that had begun (a day between two contracts keeps the scheme)."""
    with_scheme = [c for c in held if c.sick_pay]
    in_force = contracts.in_force(with_scheme, day)
    if in_force:
        return in_force[0]
    begun = [c for c in with_scheme if c.from_day <= day]
    return begun[-1] if begun else (with_scheme[0] if with_scheme else None)


def months(person, day, held=None):
    """(months on full pay, months on half pay) the scheme gives on the
    day, by the complete years of service on it. None when no contract has
    a scheme; (0, 0) before the scheme's first step is reached."""
    contract = _contract(list(person.contracts.all()) if held is None else held, day)
    if contract is None:
        return None
    service = entitlement.service_years(person.service_date or person.start_date, day)
    reached = [(Decimal(full), Decimal(half)) for after, full, half in contract.sick_pay if int(after) <= service]
    return reached[-1] if reached else (Decimal(0), Decimal(0))


def week(person, day, held=None):
    """(seconds in the person's working week, working days in it) on the
    day: the working pattern in force; without one a GP's contracted
    sessions, two to a day, and anyone else's weekly hours over their days
    a week. (0, 0) when none of these is known."""
    pattern = patterns.in_force(person, day)
    if pattern is not None:
        one = hours.GP_SESSION if person.is_gp else 3600
        worked = [int(((am + pm) * one).to_integral_value()) for _, am, pm in patterns.week(pattern)]
        if worked:
            return sum(worked), len(worked)
    if person.is_gp:
        held = list(person.contracts.all()) if held is None else held
        sessions = sum((c.weekly_amount for c in contracts.in_force(held, day) if c.unit == Contract.Unit.SESSIONS), Decimal(0))
        return int(sessions * hours.GP_SESSION), sessions / GP_DAY_SESSIONS
    one_day, known = costing.placeholder_seconds(person, day)
    if not known:
        return 0, 0
    row = costing.prorata.row_in_force(person, day)
    days = (row.days_per_week if row and row.weekly_hours is not None and row.days_per_week else None) or person.days_per_week
    return one_day * days, days


def day_seconds(person, day):
    """The person's average working day, in seconds; 0 when not known."""
    seconds, days = week(person, day)
    return int(seconds / days) if days else 0


def allowance(person, day, held=None):
    """(seconds on full pay, seconds on half pay) the scheme gives on the
    day, or None when the person has no scheme."""
    scheme = months(person, day, held)
    if scheme is None:
        return None
    seconds, _ = week(person, day, held)
    return tuple(int((m * MONTH_IN_WEEKS * seconds).to_integral_value()) for m in scheme)


def window_start(day):
    """The first day of the rolling 12 months that end on `day`."""
    return _months_back(day, WINDOW_MONTHS) + timedelta(days=1)


def _sick_days(person, exclude=None):
    """[(day, booking id, seconds)] for the person's sickness, oldest
    first. A costed entry gives each day what it cost. A dates-only entry
    (imported history, no hours of its own) gives each day what the working
    pattern has for it, or a seventh of the working week without one."""
    out = []
    rows = (Booking.objects.filter(person=person, status__in=Booking.ACTIVE, type__sickness=True)
            .prefetch_related("booking_days").order_by("first_day", "pk"))
    for b in rows:
        if exclude is not None and b.pk == exclude.pk:
            continue
        if not b.dates_only:
            out += [(bd.day, b.pk, bd.cost_seconds) for bd in b.booking_days.all() if bd.cost_seconds > 0]
            continue
        for day in b.days():
            halves = costing.pattern_seconds(person, day)
            seconds = sum(halves) if halves is not None else week(person, day)[0] // 7
            if seconds > 0:
                out.append((day, b.pk, seconds))
    return sorted(out)


def shares(person, extra=(), exclude=None):
    """Every day of the person's sickness with the pay it falls on, oldest
    first, or None when the person has no scheme. `extra` is days not saved
    yet, as (day, seconds), for showing an entry before it is made; their
    booking id is None. `exclude` is the saved entry they replace."""
    held = list(person.contracts.all())
    if not any(c.sick_pay for c in held):
        return None
    out = []
    for day, booking_id, seconds in sorted(_sick_days(person, exclude) + [(day, None, seconds) for day, seconds in extra],
                                           key=lambda r: (r[0], r[1] or 0)):
        start = window_start(day)
        before = [s for s in out if start <= s.day]         # everything earlier, a morning entry of the same day included
        full_most, half_most = allowance(person, day, held)
        full = min(seconds, max(0, full_most - sum(s.full for s in before)))
        half = min(seconds - full, max(0, half_most - sum(s.half for s in before)))
        out.append(Share(day, booking_id, seconds, full, half))
    return out


def _days(seconds, one_day):
    """Seconds as working days to one decimal place, as text ("21.7",
    "20"); None when the average day is not known."""
    if not one_day:
        return None
    days = (Decimal(seconds) / Decimal(one_day)).quantize(Decimal("0.1"))
    return str(days.to_integral_value()) if days == days.to_integral_value() else str(days)


def position(person, today=None):
    """What the person has left on the day, for their own page and their
    manager's: the scheme's full and half pay, what the last 12 months have
    used of each, and what is left, in seconds and in days. None when the
    person has no scheme."""
    today = today or timezone.localdate()
    taken = shares(person)
    if taken is None:
        return None
    start = window_start(today)
    recent = [s for s in taken if start <= s.day <= today]
    one_day = day_seconds(person, today)
    out = {"from": start, "to": today, "months": months(person, today), "one_day": one_day, "known": bool(one_day)}
    for name, most in zip(("full", "half"), allowance(person, today)):
        used = sum(getattr(s, name) for s in recent)
        left = max(0, most - used)
        out[name] = {"most": most, "used": used, "left": left,
                     "most_days": _days(most, one_day), "used_days": _days(used, one_day), "left_days": _days(left, one_day)}
    out["none_used"] = sum(s.none for s in recent)
    out["none_used_days"] = _days(out["none_used"], one_day)
    return out


def split(taken, booking_id, one_day):
    """One entry's time on full pay, on half pay and on neither, with the
    first day of each, out of shares()."""
    mine = [s for s in taken if s.booking_id == booking_id]
    out = {"total": sum(s.seconds for s in mine)}
    for name in ("full", "half", "none"):
        seconds = sum(getattr(s, name) for s in mine)
        out[name] = {"seconds": seconds, "days": _days(seconds, one_day),
                     "from": next((s.day for s in mine if getattr(s, name) > 0), None)}
    return out


def for_booking(booking):
    """split() for a saved sickness entry; None when the person has no
    scheme or the entry is not sickness."""
    if not booking.type.sickness or not booking.is_active:
        return None
    taken = shares(booking.person)
    if taken is None:
        return None
    return split(taken, booking.pk, day_seconds(booking.person, booking.first_day))


def preview(person, days, exclude=None):
    """split() for an entry being typed: `days` is its (day, seconds).
    None when the person has no scheme."""
    days = [(day, seconds) for day, seconds in days if seconds > 0]
    taken = shares(person, extra=days, exclude=exclude)
    if taken is None:
        return None
    return split(taken, None, day_seconds(person, days[0][0] if days else timezone.localdate()))
