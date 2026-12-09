"""What a day of leave costs (LEAVE-05 to 09, 16, 23) and which account it
draws on (LEAVE-17, 18).

Practice HR's working pattern (PAT-09) is what a GP's day costs: the
sessions of that weekday at 4 h 10 min, whatever the GP rota holds, because
leave is booked before that rota exists and the rota is then built around
it. A GP with no pattern costs the sessions the rota app has published.

Someone on hours costs their shifts on the rota. While the rota for the
day's week is not set, they cost the pattern's hours for that weekday, or
with no pattern their average day; either is flagged to check."""

from collections import Counter
from dataclasses import dataclass
from datetime import datetime, timedelta

from django.db.models import Q

from leave.models import BankHoliday, Booking, BookingDay
from leave.services import hours, prorata
from people.services import patterns
from shifts.models import Entry, GpSession
from shifts.services.window import monday

ACTIVE = Booking.ACTIVE


@dataclass(frozen=True)
class DayCost:
    seconds: int
    source: str
    account: str
    placeholder: bool = False
    hours_known: bool = True


def _shifts(person, day, include=None):
    rows = Entry.objects.filter(person=person, day=day, kind=Entry.Kind.SHIFT, overtime="")
    cover = Q(covered_by__isnull=True)
    if include is not None:
        cover |= Q(covered_by=include)
    return rows.filter(cover)


def rota_seconds(person, day, include=None):
    worked = sum((e.hours for e in _shifts(person, day, include)), timedelta(0))
    sessions = GpSession.objects.filter(person=person, day=day).count()
    return int(worked.total_seconds()) + sessions * hours.GP_SESSION


def is_placeholder(person, day):
    """LEAVE-06: the rota "has not been set" for a day when the person's
    Monday-to-Sunday week holds no entry and no session. A GP never has one."""
    if person.is_gp:
        return False
    first = monday(day)
    week = (first, first + timedelta(days=6))
    return not (Entry.objects.filter(person=person, day__range=week).exists()
                or GpSession.objects.filter(person=person, day__range=week).exists())


def pattern_seconds(person, day):
    """PAT-09: (morning, afternoon) of `day` on the working pattern in force,
    in seconds: hours as they are, a GP's sessions at 4 h 10 min. None when
    the person has no pattern in force that day."""
    pattern = patterns.in_force(person, day)
    if pattern is None:
        return None
    one = hours.GP_SESSION if person.is_gp else 3600
    am, pm = patterns.halves(pattern, day)
    return int((am * one).to_integral_value()), int((pm * one).to_integral_value())


def pattern_shown(person, day):
    """The working pattern in force on `day` for the profile, or the first
    one to come when none is in force yet: its date, the days worked with
    their time, and the week's total. None when Practice HR has sent none."""
    pattern = patterns.in_force(person, day) or person.patterns.order_by("effective_from").first()
    if pattern is None:
        return None
    one = hours.GP_SESSION if person.is_gp else 3600
    days = [(name, int(((am + pm) * one).to_integral_value())) for name, am, pm in patterns.week(pattern)]
    return {"from": pattern.effective_from, "days": days, "total": sum(seconds for _, seconds in days)}


def placeholder_seconds(person, day):
    """Weekly hours ÷ days per week from the Allowance row in force that day
    when it carries hours, else the person's figures; (0, False) when
    neither is set, so the caller can say so. A row with hours but no days
    per week (one refresh made, not yet confirmed with its days) takes the
    person's days."""
    row = prorata.row_in_force(person, day)
    if row and row.weekly_hours is not None:
        weekly, days = row.weekly_hours, row.days_per_week or person.days_per_week
    else:
        weekly, days = person.weekly_hours, person.days_per_week
    if weekly is None or not days:
        return 0, False
    return hours.from_hours(weekly) // days, True


def account_for(leave_type, day):
    if leave_type.draws_from == "annual" and BankHoliday.objects.filter(day=day).exists():
        return "bank_holiday"
    return leave_type.draws_from


def cost(person, leave_type, day, part, start=None, finish=None, include=None):
    account = account_for(leave_type, day)
    if part == "times":
        anchor = datetime(2000, 1, 1)
        seconds = int((datetime.combine(anchor, finish) - datetime.combine(anchor, start)).total_seconds())
        return DayCost(seconds, "times", account)
    # The pattern knows the morning from the afternoon, so a half day is its
    # own half, not half the day.
    if person.is_gp:
        halves = pattern_seconds(person, day)
        if halves is not None:          # final: the GP rota is built around the leave, so it cannot say what was lost
            return DayCost({"am": halves[0], "pm": halves[1]}.get(part, sum(halves)), "pattern", account)
    whole = rota_seconds(person, day, include)
    placeholder, known = False, True
    if whole == 0 and is_placeholder(person, day):
        halves = pattern_seconds(person, day)
        if halves is not None:          # flagged to check, as an average day is; a day the pattern leaves out is not
            seconds = {"am": halves[0], "pm": halves[1]}.get(part, sum(halves))
            return DayCost(seconds, "pattern", account, placeholder=bool(seconds))
        whole, known = placeholder_seconds(person, day)
        placeholder = True
    if part in ("am", "pm"):
        return DayCost(whole // 2, "half", account, placeholder, known)
    if placeholder:
        return DayCost(whole, "placeholder", account, True, known)
    return DayCost(whole, "rota" if whole else "none", account)


def suggestion(person, day):
    """LEAVE-16: the most common rota cost on that weekday over the four
    weeks before the holiday; ties go to the larger figure; 0 when none."""
    figures = Counter(rota_seconds(person, day - timedelta(weeks=w)) for w in range(1, 5))
    best = max(figures.items(), key=lambda kv: (kv[1], kv[0]))
    return best[0]


def active_day(person, day):
    return (BookingDay.objects.filter(booking__person=person, day=day, booking__status__in=ACTIVE)
            .select_related("booking__type").first())
