"""Who else in the team is off, for the manager deciding a request: the
clashes named on Waiting for approval, and the team's week in the Decide
pop-up. Read only, and it informs: nothing here stops an approval."""

from dataclasses import dataclass
from datetime import timedelta
from urllib.parse import urlencode

from django.db.models import Q

from leave.models import Booking
from leave.services import serialize
from people.models import Person
from shifts.models import Entry, GpSession
from shifts.services import render
from shifts.services.window import clamp_weeks, monday

NAMES = 3      # on the list; the pop-up names everyone
WEEKS = 2      # drawn in the pop-up; the rota has the rest
PARTS = {"whole": "", "am": " (morning)", "pm": " (afternoon)"}


@dataclass
class Clashes:
    off: int
    asking: int
    lines: list        # one per person

    @property
    def flag(self):
        return ", ".join(x for x in (f"{self.off} off" if self.off else "", f"{self.asking} also asking" if self.asking else "") if x)

    @property
    def first(self):
        return self.lines[:NAMES]

    @property
    def more(self):
        return len(self.lines) - len(self.first)


def _part(b):
    return f" ({b.start:%H:%M}–{b.finish:%H:%M})" if b.part == "times" else PARTS[b.part]


def _dates(b, first, last):
    """The days of `b` that fall in first..last: "Wed 17 – Fri 19 Feb"."""
    f, l = max(b.first_day, first), min(b.last_day, last)
    if f == l:
        return f"{f:%a %-d %b}{_part(b)}"
    start = f"{f:%a %-d}" if (f.year, f.month) == (l.year, l.month) else f"{f:%a %-d %b}"
    return f"{start} – {l:%a %-d %b}"


def _line(rows, asked):
    off = ", ".join(_dates(o, asked.first_day, asked.last_day) for o in rows if o.is_active)
    asking = ", ".join(_dates(o, asked.first_day, asked.last_day) for o in rows if not o.is_active)
    return f"{rows[0].person.name} " + ", ".join(x for x in (off and f"off {off}", asking and f"has asked for {asking}") if x)


def _employed(person, first, last):
    return person.start_date <= last and (person.end_date is None or person.end_date >= first)


def clashes(requests):
    """{booking pk: Clashes} for each booking whose person has a team: the
    teammates off, or asking to be, on any of its days. One query however
    many bookings. People off come first, then those asking, by date."""
    requests = [b for b in requests if b.person.team_id]
    if not requests:
        return {}
    rows = list(Booking.objects.filter(person__team__in={b.person.team_id for b in requests}, person__display_on_rota=True,
                                       status__in=Booking.LIVE, first_day__lte=max(b.last_day for b in requests),
                                       last_day__gte=min(b.first_day for b in requests))
                .select_related("person").order_by("first_day", "person__last_name", "person__first_name", "pk"))
    out = {}
    for b in requests:
        people = {}
        for o in rows:
            if (o.person_id != b.person_id and o.person.team_id == b.person.team_id and o.first_day <= b.last_day
                    and o.last_day >= b.first_day and _employed(o.person, b.first_day, b.last_day)):
                people.setdefault(o.person_id, []).append(o)
        off = [p for p in people.values() if any(o.is_active for o in p)]
        asking = [p for p in people.values() if not any(o.is_active for o in p)]
        out[b.pk] = Clashes(len(off), len(asking), [_line(p, b) for p in off + asking])
    return out


def _shift(e):
    """A shift short enough for a narrow column; `full` is the rota's line."""
    if e.kind != Entry.Kind.SHIFT:
        return {"text": e.text, "full": e.text}
    words = [f"{e.start:%H:%M}–{e.finish:%H:%M}", e.department.name if e.department else "", "WFH" if e.wfh else ""]
    return {"text": " ".join(w for w in words if w), "full": render.line(e)}


def _leave(row):
    part = f" ({row['times']})" if row["part"] == "times" else PARTS[row["part"]]
    pending = row["status"] == "pending"
    return {"text": f"{row['label']}{part}{', requested' if pending else ''}", "colour": row["colour"], "pending": pending}


def week(b, user):
    """The team's rota for the whole weeks the booking touches, WEEKS at
    most; None for a person with no team. Not shifts.services.window.payload:
    that applies the viewer's own rota options, which would hide teammates."""
    if not b.person.team_id:
        return None
    first, end = monday(b.first_day), monday(b.last_day) + timedelta(days=6)
    last = min(end, first + timedelta(days=7 * WEEKS - 1))
    team = (Person.objects.filter(team=b.person.team_id, display_on_rota=True, start_date__lte=b.last_day)
            .filter(Q(end_date__isnull=True) | Q(end_date__gte=b.first_day)).exclude(pk=b.person_id)
            .order_by("display_order", "last_name", "first_name"))
    people = [b.person, *team]
    work = {}
    for s in GpSession.objects.filter(person__in=people, day__range=(first, last)):
        text = f"{s.part} {s.label}"
        work.setdefault((s.person_id, s.day), []).append({"text": text, "full": f"{text} {s.site}".strip()})
    for e in (Entry.objects.filter(person__in=people, day__range=(first, last), covered_by__isnull=True)
              .exclude(kind=Entry.Kind.SEPARATOR).select_related("department").order_by("position")):
        work.setdefault((e.person_id, e.day), []).append(_shift(e))
    leave = serialize.leave_for(people, first, last, user)
    busy = {day for _, day in work} | {day for days in leave.values() for day in days}
    days = [d for d in (first + timedelta(days=i) for i in range((last - first).days + 1))
            if d.weekday() < 5 or b.first_day <= d <= b.last_day or d in busy or d.isoformat() in busy]
    rows = []
    for p in people:
        away = leave.get(p.pk, {})
        rows.append({"person": p, "asking": p.pk == b.person_id, "cells": [
            {"leave": _leave(away[d.isoformat()]) if d.isoformat() in away else None, "work": work.get((p.pk, d), [])}
            for d in days]})
    return {"days": days, "rows": rows, "cut": last < end}


def rota_url(b):
    """The rota at the booking's weeks, for its person's team."""
    first = monday(b.first_day)
    q = {"from": first.isoformat(), "weeks": clamp_weeks((monday(b.last_day) - first).days // 7 + 1)}
    if b.person.team_id:
        q["team"] = b.person.team_id
    return f"/rota/?{urlencode(q)}"
