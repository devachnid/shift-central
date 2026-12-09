"""Working patterns, copied from Practice HR (PAT-09). Practice HR keeps a
person's working week as dated versions, each with a morning and an
afternoon figure for the days worked, and sends them with each person in
its people feed. The sync copies them here and leave costs a day from the
version in force (leave.services.costing).

The figures stay in Practice HR's unit, hours or sessions; costing turns
them into time."""

from datetime import date
from decimal import Decimal, InvalidOperation

from people.models import WorkingPattern

TWO_PLACES = Decimal("0.01")
WEEKDAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")


def _units(value):
    """A morning or afternoon as Practice HR sends it: a string, "3.50"."""
    if not isinstance(value, str):
        raise ValueError
    try:
        number = Decimal(value)
    except InvalidOperation:
        raise ValueError from None
    if not number.is_finite() or not 0 <= number <= 24:
        raise ValueError
    return str(number.quantize(TWO_PLACES))


def parse(rows):
    """Practice HR's versions as WorkingPattern's fields, oldest first.
    Anything missing or unreadable raises ValueError, KeyError or TypeError.
    Two versions from the same date (one in each of two spells of work)
    keep the later one sent."""
    versions = {}
    for raw in rows:
        days = {}
        for d in raw["days"]:
            weekday = d["weekday"]
            if not isinstance(weekday, int) or isinstance(weekday, bool) or not 0 <= weekday <= 6:
                raise ValueError
            days[str(weekday)] = [_units(d["am"]), _units(d["pm"])]
        versions[date.fromisoformat(raw["effective_from"])] = dict(sorted(days.items()))
    return [{"effective_from": day, "days": versions[day]} for day in sorted(versions)]


def copy(person, versions):
    """Replace the person's copied patterns with Practice HR's. Unchanged
    rows are left as they are, so a run that brings nothing new writes
    nothing. Returns whether anything was written."""
    have = [{"effective_from": p.effective_from, "days": p.days} for p in person.patterns.order_by("effective_from")]
    if have == versions:
        return False
    person.patterns.all().delete()
    WorkingPattern.objects.bulk_create([WorkingPattern(person=person, **v) for v in versions])
    return True


def in_force(person, day):
    """The version whose date is the latest on or before `day`, or None."""
    return person.patterns.filter(effective_from__lte=day).order_by("-effective_from").first()


def halves(pattern, day):
    """(morning, afternoon) of `day` in the pattern's unit; a weekday the
    pattern leaves out is not worked."""
    am, pm = pattern.days.get(str(day.weekday()), ("0", "0"))
    return Decimal(am), Decimal(pm)


def week(pattern):
    """[(weekday name, morning, afternoon)] for the days worked, Monday first."""
    return [(WEEKDAYS[int(k)], Decimal(am), Decimal(pm)) for k, (am, pm) in sorted(pattern.days.items())
            if Decimal(am) or Decimal(pm)]
