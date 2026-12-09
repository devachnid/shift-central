"""A one-off import of approved future leave from the old leave system's
CSV export (the import_old_leave command). Each row is booked through
bookings.book as a manager's booking, so the rules, the costing and the
audit are the ones a booking typed on the Time off page gets; no email
goes out.

The export: one row a booking, fields split by ";", NULL written as \\0,
rows ended by CRLF (a comment may hold a bare line break or a ";").
start and end are midnights, and end is the morning after the last day.
duration is hours, or sessions for a GP. Only leave still to come is
booked: a row that ended before today is left, whichever year it is in
(nobody's 2026 is counted here).

What a day costs. A GP's days are fixed at the old system's sessions,
4 h 10 min each, split evenly over the days: the sessions for a far-off
day may not be on the GP rota yet, and a day with none would cost
nothing. Everyone else is costed here (the rota, or an average day), and
the old figure is reported beside it where the two differ. A row that
needs an average day for someone whose weekly hours or days per week are
not set is left: it would be booked at no cost, and nothing re-costs it
when the hours are typed in later.

A booking carries "Old leave system no. N." at the start of its manager
note, which is how a second run knows row N is already here, whatever
has been done to the booking since."""

import re
from dataclasses import dataclass
from datetime import datetime, time, timedelta
from decimal import Decimal, InvalidOperation

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from leave.models import Booking, LeaveType
from leave.services import bookings, hours
from leave.services.common import LeaveError, span
from people.models import Person

HEADER = ["id", "user_id", "start", "end", "leave_type_id", "duration", "duration_TOIL", "comments", "approved", "active",
          "created_at", "updated_at", "deleted_at", "Leave description", "name"]
BEFORE, AFTER = 7, 7                    # fields before and after the comment, which may itself hold a ";"
NULLS = {"", "\\0", "\\N", "NULL", "\x00"}
NEW_ROW = re.compile(r"^\d+;\d+;\d{4}-\d{2}-\d{2} ")
TYPES = {"annual leave": "Holiday"}     # the old name of a type that is called something else here
MARK = "Old leave system no."
MIDNIGHT = time(0, 0)


class FileError(Exception):
    """The file is not the old leave system's export."""


@dataclass(frozen=True)
class Row:
    old_id: int
    start: datetime
    end: datetime
    duration: Decimal
    comment: str
    approved: bool
    active: bool
    deleted: bool
    kind: str
    name: str


@dataclass(frozen=True)
class Line:
    """What became of a row. outcome: booked, already, left or deleted;
    check: booked, with a cost for a manager to look at."""
    old_id: int
    what: str
    outcome: str
    detail: str = ""
    check: bool = False


def _squash(text):
    return " ".join(text.split())


def _when(text, old_id, field):
    try:
        return datetime.strptime(text.strip(), "%Y-%m-%d %H:%M:%S")
    except ValueError:
        raise FileError(f"Row {old_id}: could not read the {field}, {text.strip()!r}") from None


def read(text):
    """The export as Rows, in its order. FileError when the first line is
    not the export's, or a row cannot be read."""
    lines = re.split(r"\r\n|\n", text.lstrip("﻿"))
    if [name.strip() for name in lines[0].split(";")] != HEADER:
        raise FileError("This is not the old leave system's export: its first line should be " + ";".join(HEADER))
    records = []
    for raw in lines[1:]:
        if NEW_ROW.match(raw):
            records.append(raw)
        elif raw.strip():
            if not records:
                raise FileError(f"Could not read the line after the first: {raw[:60]!r}")
            records[-1] += " " + raw            # a line break inside the comment
    rows = []
    for record in records:
        parts = record.split(";")
        old_id = parts[0]
        if len(parts) < len(HEADER):
            raise FileError(f"Row {old_id}: {len(parts)} fields where the export has {len(HEADER)}")
        head, comment, tail = parts[:BEFORE], ";".join(parts[BEFORE:len(parts) - AFTER]), [p.strip() for p in parts[-AFTER:]]
        try:
            duration = Decimal(head[5].strip())
        except InvalidOperation:
            raise FileError(f"Row {old_id}: could not read the duration, {head[5]!r}") from None
        rows.append(Row(old_id=int(old_id), start=_when(head[2], old_id, "start"), end=_when(head[3], old_id, "end"),
                        duration=duration, comment=_squash(comment), approved=tail[0] == "1", active=tail[1] == "1",
                        deleted=tail[4] not in NULLS, kind=_squash(tail[5]), name=_squash(tail[6])))
    return rows


# --- one row --------------------------------------------------------------

class _Left(Exception):
    """This row is for a person to enter by hand; the message says why."""


def _person(row, first, matches):
    email = matches.get(_squash(row.name).lower())
    if email:
        found = list(Person.objects.filter(email__iexact=email))
        if not found:
            raise _Left(f"--match names {email}, and nobody here has that work email")
    else:
        key = _squash(row.name).lower()
        found = [p for p in Person.objects.all()
                 if key in (_squash(p.name).lower(), _squash(f"{p.first_name} {p.last_name}").lower())]
        if not found:
            raise _Left(f"nobody here is called {row.name} (name them with --match \"{row.name}=their work email\")")
    employed = [p for p in found if p.current(first)]
    if len(employed) > 1:
        raise _Left(f"{len(employed)} people here are called {row.name} (name the one with --match \"{row.name}=their work email\")")
    if not employed:
        raise _Left(f"{found[0].name} is not employed on {first:%-d %b %Y}")
    return employed[0]


def _type(row):
    leave_type = LeaveType.objects.filter(name__iexact=TYPES.get(row.kind.lower(), row.kind), archived=False).first()
    if leave_type is None:
        raise _Left(f"there is no leave type called {row.kind} here")
    return leave_type


def _gp_costs(row, days):
    """A GP's days at the old system's sessions, the same on each day."""
    each = row.duration / len(days)
    if row.duration <= 0 or each != each.to_integral_value():
        raise _Left(f"{hours.plain(row.duration)} sessions over {len(days)} days does not come to whole sessions a day")
    return {day: int(each) * hours.GP_SESSION for day in days}, int(each)


def _book(user, row, matches):
    if not row.active:
        raise _Left("it is not active in the old system")
    if not row.approved:
        raise _Left("it is not approved in the old system")
    if row.start.time() != MIDNIGHT or row.end.time() != MIDNIGHT:
        raise _Left(f"it runs from {row.start:%-d %b %H:%M} to {row.end:%-d %b %H:%M}, which is not whole days")
    first, last = row.start.date(), row.end.date() - timedelta(days=1)
    if last < first:
        raise _Left("it ends before it starts")
    if last < timezone.localdate():
        raise _Left(f"it is in the past (it ended on {last:%-d %b %Y}); only leave still to come is imported")
    person, leave_type = _person(row, first, matches), _type(row)
    cannot = f"{user.email} cannot book leave for {person.name}: it is their own, or someone they do not manage"
    if not bookings.may_book(user, person):
        raise _Left(cannot)
    days = list(Booking(first_day=first, last_day=last).days())
    costs, each = _gp_costs(row, days) if person.is_gp else (None, 0)
    if not person.is_gp and not all(c.hours_known for c in bookings.preview(person, leave_type, first, last, Booking.Part.WHOLE)):
        # Booked now it would cost nothing, and setting the hours afterwards re-costs no booking.
        raise _Left(f"{person.name} has no weekly hours or days per week here, so an average day cannot be worked out; "
                    "set them on the profile (Pay & time off) and run this again")
    try:
        booking = bookings.book(user, person, leave_type, first, last, Booking.Part.WHOLE,
                                note=f"{MARK} {row.old_id}. {row.comment}".strip(), costs=costs, quiet=True)
    except PermissionDenied:
        raise _Left(cannot) from None
    except LeaveError as e:
        raise _Left(e.message) from None
    cost = list(booking.booking_days.all())
    total = sum(bd.cost_seconds for bd in cost)
    if person.is_gp:
        return f"{hours.fmt(total)}, fixed at {each} session{'' if each == 1 else 's'} a day", False
    said, check = [hours.fmt(total) if total else "no cost"], False
    old = hours.from_hours(row.duration)
    if old != total:
        said.append(f"the old system had {hours.fmt(old)}")
        check = True
    for basis, count in (("the working pattern", sum(1 for bd in cost if bd.placeholder and bd.source == "pattern")),
                         ("an average day", sum(1 for bd in cost if bd.placeholder and bd.source != "pattern"))):
        if count:
            said.append(f"{count} day{'' if count == 1 else 's'} on {basis}, no rota yet")
    return "; ".join(said), check


def _what(row):
    probe = Booking(first_day=row.start.date(), last_day=max(row.start.date(), row.end.date() - timedelta(days=1)))
    return f"{row.name}, {TYPES.get(row.kind.lower(), row.kind)}, {span(probe)}"


def run(user, text, skip=(), matches=None, dry_run=False):
    """Book every row of the export that can be booked, as `user` (an
    all-teams manager), and return a Line for each row. `skip` is old ids
    to leave out; `matches` is {old name: work email} for a name that is
    not the person's name here. One transaction: a dry run undoes it all."""
    rows, skip = read(text), {int(n) for n in skip}
    matches = {_squash(name).lower(): email.strip() for name, email in (matches or {}).items()}
    out = []
    with transaction.atomic():
        for row in rows:
            what = _what(row)
            if row.deleted:
                out.append(Line(row.old_id, what, "deleted"))
            elif row.old_id in skip:
                out.append(Line(row.old_id, what, "left", "left out with --skip"))
            elif Booking.objects.filter(manager_note__startswith=f"{MARK} {row.old_id}.").exists():
                out.append(Line(row.old_id, what, "already"))
            else:
                try:
                    detail, check = _book(user, row, matches)
                except _Left as why:
                    out.append(Line(row.old_id, what, "left", str(why)))
                else:
                    out.append(Line(row.old_id, what, "booked", detail, check))
        if dry_run:
            transaction.set_rollback(True)
    return out
