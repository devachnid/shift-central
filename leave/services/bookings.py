"""The booking lifecycle (spec section 4). Every function audits under
leave.booking against the person; every write is one transaction; emails
go after the commit through leave.services.notify, which never raises."""

from datetime import timedelta

from django.core.exceptions import PermissionDenied
from django.db import transaction
from django.utils import timezone

from leave.models import Booking, BookingDay
from leave.services import balances, blackouts, costing, hours, notify, sickness, years
from leave.services.common import LeaveError, describe
from people.services import access, audit
from shifts.models import Entry
from shifts.services import render
from shifts.services.entries import _touch



# --- who may --------------------------------------------------------------

def may_request(user, person):
    return access.is_self(user, person)


def may_book(user, person):
    return access.can_manage(user, person) or (access.is_self(user, person) and person.own_leave_without_approval)


def may_decide(user, booking):
    return access.can_manage(user, booking.person)


def may_view_detail(user, booking):
    return access.is_self(user, booking.person) or access.can_manage(user, booking.person)


# --- checks ---------------------------------------------------------------

def _check_dates(person, first, last, part, start, finish, was=None):
    """The shape of the dates and times, and that the days are in this leave
    year or the next. For an edit (`was`, the booking as it stands) only the
    days it adds are held to the years, so a booking begun last year can
    still be cut short."""
    if first > last:
        raise LeaveError("dates", "The last day is before the first")
    if part != "whole" and first != last:
        raise LeaveError("dates", "A half day or times is one day")
    if part == "times" and (start is None or finish is None or start >= finish):
        raise LeaveError("dates", "Give a start before a finish")
    if part != "times" and (start or finish):
        raise LeaveError("dates", "Times are for a timed booking only")
    allowed = years.years_for(person)
    if was is None:
        ends = [first, last]
    else:
        ends = []
        if first < was.first_day:
            ends += [first, min(last, was.first_day - timedelta(days=1))]
        if last > was.last_day:
            ends += [max(first, was.last_day + timedelta(days=1)), last]
    if any(years.year_of(person, day) not in allowed for day in ends):
        raise LeaveError("dates", "Leave can be booked in this leave year and the next")


def _check_dates_only(leave_type, first, last, part):
    """A past schedule entry: whole days of a sickness type, already gone
    (MIG-05). The leave-year rule does not apply: 2026 is typed in 2027."""
    if not leave_type.sickness:
        raise LeaveError("type", f"{leave_type.name} does not count as sickness; the past schedule is for sickness only")
    if part != Booking.Part.WHOLE:
        raise LeaveError("part", "A past schedule entry is whole days")
    if first > last:
        raise LeaveError("dates", "The last day is before the first")
    if last >= timezone.localdate():
        raise LeaveError("dates", "The past schedule is for days already gone; book today's sickness as time off")


def _check_overlap(person, first, last, exclude=None):
    rows = Booking.objects.filter(person=person, status__in=Booking.LIVE, first_day__lte=last, last_day__gte=first)
    if exclude is not None:
        rows = rows.exclude(pk=exclude.pk)
    clash = rows.first()
    if clash is not None:
        raise LeaveError("overlap", f"{clash.label} is already booked for {clash.first_day:%-d %b}")


def preview(person, leave_type, first, last, part, start=None, finish=None):
    probe = Booking(person=person, type=leave_type, first_day=first, last_day=last, part=part, start=start, finish=finish)
    return [costing.cost(person, leave_type, d, part, start, finish) for d in probe.days()]


def pools(person, items):
    """What a booking takes, by balance: {(pool, year): seconds} for
    (day, account, seconds) items. Annual leave and bank holidays are one
    pool per leave year (the bank holiday balance moves into annual leave,
    so the statement's available figure is the two together); TOIL never
    resets, so it is one pool whatever the year (year None). Days that draw
    on nothing are left out."""
    out = {}
    for day, account, seconds in items:
        if account == "none":
            continue
        key = ("toil", None) if account == "toil" else ("annual", years.year_of(person, day))
        out[key] = out.get(key, 0) + seconds
    return out


def pool_available(person, pool, year):
    """The figure a request is checked against: annual leave (bank holidays
    included) available in the year, or TOIL available."""
    if pool == "toil":
        return balances.available(person, years.year_of(person, timezone.localdate()), "toil")
    return balances.available(person, year, "annual")


def _check_balance(person, first, last, costs):
    spent = pools(person, zip(Booking(first_day=first, last_day=last).days(), (c.account for c in costs), (c.seconds for c in costs)))
    several = len([1 for pool, _ in spent if pool == "annual"]) > 1
    for (pool, year), seconds in sorted(spent.items(), key=lambda kv: (kv[0][0], kv[0][1] or first)):
        if seconds == 0:
            continue
        available = pool_available(person, pool, year)
        if seconds > available:
            what = "TOIL" if pool == "toil" else "annual leave (bank holidays included)" + (f" in {years.label(year)}" if several else "")
            raise LeaveError("balance", f"This would take {hours.fmt(seconds)} of {what} and {hours.fmt(max(available, 0))} is available")


def suggestion_for(person, day):
    return costing.suggestion(person, day)


# --- request and book -----------------------------------------------------

def _paid_for(leave_type, paid):
    """The paid flag a booking of the type carries: the manager's choice, or
    the type's default when they left it at "—" (None), where the type
    offers one; otherwise None, or False for a type that is always unpaid
    (it says so itself, whatever it is called)."""
    if leave_type.paid_choice:
        return leave_type.default_paid if paid is None else bool(paid)
    return None if leave_type.default_paid else False


def _new(user, person, leave_type, first, last, part, start, finish, description, paid, note, status):
    if leave_type.archived:
        raise LeaveError("type", "That leave type is no longer in use")
    paid = _paid_for(leave_type, paid)
    return Booking(person=person, type=leave_type, first_day=first, last_day=last, part=part, start=start, finish=finish,
                   description=(description or "").strip()[:80], paid=paid, status=status, requested_by=user,
                   staff_note=(note or "")[:300] if status == Booking.Status.PENDING else "",
                   manager_note=(note or "")[:300] if status != Booking.Status.PENDING else "")


def _reread(booking):
    """The booking as it stands now. The caller's instance may be stale (a
    second worker decided it meanwhile); call inside the transaction, where
    SQLite's IMMEDIATE mode has already serialised writers."""
    return Booking.objects.select_related("person", "type").get(pk=booking.pk)


def _mail(send, *args):
    """Send after the outermost commit, never inside a write lock or before
    a rollback; at once when no transaction is open."""
    transaction.on_commit(lambda: send(*args))


def _trigger_before(person, leave_type, was=None):
    """The person's trigger level before a write that touches sickness, or
    None when the write does not."""
    if leave_type.sickness or (was is not None and was.type.sickness):
        return sickness.level_for(person)
    return None


def _trigger_after(person, before, dates_only=False):
    """Compare with the level after the write, inside the transaction.
    Returns (the level to email the managers about, or 0; the audit note's
    suffix, or ""). The level rose to be told of; a dates-only entry is
    never told of (the manager is typing history)."""
    if before is None:
        return 0, ""
    after = sickness.level_for(person)
    if after <= before:
        return 0, ""
    return (0 if dates_only else after), f"; {sickness.level_label(after)} reached"


def _trigger_mail(person, reached, base_url):
    """After the write's own transaction, like the other mail."""
    if reached:
        _mail(notify.trigger_reached, person, reached, sickness.instances(person), base_url)


def request(user, person, leave_type, first, last, part, start=None, finish=None, description="", paid=None, note="", base_url=""):
    if not may_request(user, person):
        raise PermissionDenied("you can only request your own leave")
    if not leave_type.requestable:
        raise LeaveError("type", f"{leave_type.name} is recorded by a manager, not requested")
    _check_dates(person, first, last, part, start, finish)
    for day in Booking(first_day=first, last_day=last).days():
        if blackouts.blocks(person, day):
            raise LeaveError("blackout", f"Leave cannot be requested for {day:%a %-d %b}")
    costs = preview(person, leave_type, first, last, part, start, finish)
    _check_balance(person, first, last, costs)
    booking = _new(user, person, leave_type, first, last, part, start, finish, description, paid, note, Booking.Status.PENDING)
    with transaction.atomic():
        _check_overlap(person, first, last)
        booking.save()
        audit.record_as(user, "leave.booking", person.pk, {"booking": ("", describe(booking, sum(c.seconds for c in costs)))}, note="requested")
    _mail(notify.request_made, booking, base_url)
    return booking


def _type_costs(user, rows, costs, note):
    """A manager's typed figures become overrides on the booking's days (a
    typed figure is always an override, so a bank holiday day reads "bank
    holiday" even at the rota's cost). Returns the audit lines: a changed
    figure, or the same figure that is now a manager's rather than costed
    (the rota, an average day, a half day)."""
    changes = {}
    for bd in rows:
        typed = (costs or {}).get(bd.day)
        if typed is None or (bd.source == BookingDay.Source.OVERRIDE and bd.cost_seconds == int(typed)):   # an unchanged figure keeps its note
            continue
        before, was = bd.cost_seconds, bd.source
        bd.cost_seconds, bd.source, bd.placeholder = int(typed), BookingDay.Source.OVERRIDE, False
        bd.override_by, bd.override_note = user, note[:300]
        bd.save()
        if before != bd.cost_seconds:
            changes[f"cost {bd.day.isoformat()}"] = (hours.fmt(before), hours.fmt(bd.cost_seconds))
        elif was != BookingDay.Source.OVERRIDE:
            changes[f"cost {bd.day.isoformat()}"] = (f"{hours.fmt(before)} ({BookingDay.Source(was).label.lower()})", f"{hours.fmt(before)} (override)")
    return changes


def book(user, person, leave_type, first, last, part, start=None, finish=None, description="", paid=None, note="", costs=None, base_url="", dates_only=False, quiet=False):
    """A manager's booking, approved as it is made. `costs` is {day: seconds}
    typed on the Advanced tab; each becomes an override. Only a manager's
    typed figures count: a person booking their own leave is costed from
    the rota. `quiet` sends the managers no email (the one-off import of
    old leave, leave.services.old_import)."""
    if not may_book(user, person):
        raise PermissionDenied("you don't manage this person")
    if not access.can_manage(user, person):
        costs = None
    if dates_only:
        if costs:
            raise LeaveError("part", "A past schedule entry is whole days with no hours")
        _check_dates_only(leave_type, first, last, part)
    else:
        _check_dates(person, first, last, part, start, finish)
    booking = _new(user, person, leave_type, first, last, part, start, finish, description, paid, note, Booking.Status.APPROVED)
    booking.decided_by, booking.decided_at, booking.dates_only = user, timezone.now(), dates_only
    with transaction.atomic():
        before_level = _trigger_before(person, leave_type)
        _check_overlap(person, first, last)
        booking.save()
        days = _apply(booking)
        _type_costs(user, days, costs, note or "set when booked")
        reached, suffix = _trigger_after(person, before_level, dates_only)
        audit.record_as(user, "leave.booking", person.pk, {"booking": ("", describe(booking))},
                        note=("dates only (past schedule)" if dates_only else "booked by a manager") + suffix)
    if not quiet:
        _trigger_mail(person, reached, base_url)
        _after_apply(booking, days, base_url)
    return booking


def approve(user, booking, note="", base_url=""):
    if not may_decide(user, booking):
        raise PermissionDenied("you don't manage this person")
    with transaction.atomic():
        fresh = _reread(booking)
        if fresh.status != Booking.Status.PENDING:
            raise LeaveError("status", "This request has already been decided")
        _check_overlap(fresh.person, fresh.first_day, fresh.last_day, exclude=fresh)
        before = describe(fresh)
        fresh.status, fresh.decided_by, fresh.decided_at, fresh.manager_note = Booking.Status.APPROVED, user, timezone.now(), (note or "")[:300]
        fresh.save()
        days = _apply(fresh)
        audit.record_as(user, "leave.booking", fresh.person_id, {"booking": (before, describe(fresh))}, note="approved")
    booking.refresh_from_db()
    _mail(notify.decided, fresh, base_url)
    _after_apply(fresh, days, base_url)


def decline(user, booking, note="", base_url=""):
    if not may_decide(user, booking):
        raise PermissionDenied("you don't manage this person")
    with transaction.atomic():
        fresh = _reread(booking)
        if fresh.status != Booking.Status.PENDING:
            raise LeaveError("status", "This request has already been decided")
        before = describe(fresh)
        fresh.status, fresh.decided_by, fresh.decided_at, fresh.manager_note = Booking.Status.DECLINED, user, timezone.now(), (note or "")[:300]
        fresh.save()
        audit.record_as(user, "leave.booking", fresh.person_id, {"booking": (before, describe(fresh))}, note="declined")
    booking.refresh_from_db()
    _mail(notify.decided, fresh, base_url)


# --- apply and undo -------------------------------------------------------

def _remaining(original_start, original_finish, start, finish):
    """What is left of a shift once the leave start-finish is taken from it:
    the leave at the start leaves the end, otherwise the shift stops where
    the leave begins."""
    if start == original_start:
        return finish, original_finish
    return original_start, start


def _shorten(booking, day):
    """The one uncovered shift whose span contains the leave; returns the
    entry and its original times, or (None, None, None)."""
    for e in Entry.objects.filter(person=booking.person, day=day, kind=Entry.Kind.SHIFT, covered_by__isnull=True).order_by("position"):
        if e.start <= booking.start and e.finish >= booking.finish:
            original = (e.start, e.finish)
            e.start, e.finish = _remaining(*original, booking.start, booking.finish)
            if e.start >= e.finish:
                # the leave is the whole shift: keep the row, cover it instead
                e.start, e.finish = original
                return e, None, None
            e.save(update_fields=["start", "finish", "updated_at"])
            return e, original[0], original[1]
    return None, None, None


def _cut(booking, bd):
    """Cover or shorten the day's shift around a timed booking and record it
    on the BookingDay, as booking it does."""
    entry, s, f = _shorten(booking, bd.day)
    if entry is not None and s is None:
        Entry.objects.filter(pk=entry.pk).update(covered_by=bd)
        if bd.original_start is not None:      # times left from a shift since deleted
            bd.shortened_entry, bd.original_start, bd.original_finish = None, None, None
            bd.save(update_fields=["shortened_entry", "original_start", "original_finish"])
    elif entry is not None:
        bd.shortened_entry, bd.original_start, bd.original_finish = entry, s, f
        bd.save(update_fields=["shortened_entry", "original_start", "original_finish"])
    elif bd.original_start is not None:        # no shift holds the leave now: forget the old one's times
        bd.shortened_entry, bd.original_start, bd.original_finish = None, None, None
        bd.save(update_fields=["shortened_entry", "original_start", "original_finish"])


def _apply(booking):
    """Cost each day, write its BookingDay, cover or shorten the entries,
    record a DayChange where the day's text changes. Inside the caller's
    transaction."""
    if booking.dates_only:
        return []
    days = []
    for day in booking.days():
        before = render.day_text(booking.person, day)
        c = costing.cost(booking.person, booking.type, day, booking.part, booking.start, booking.finish)
        bd = BookingDay.objects.create(booking=booking, day=day, cost_seconds=c.seconds, source=c.source, account=c.account, placeholder=c.placeholder)
        if booking.part == Booking.Part.TIMES:
            _cut(booking, bd)
        else:
            Entry.objects.filter(person=booking.person, day=day, covered_by__isnull=True).update(covered_by=bd)
        if render.day_text(booking.person, day) != before:
            _touch(booking.person, day, before=before)
        days.append(bd)
    return days


def _undo(booking):
    for bd in BookingDay.objects.filter(booking=booking).select_related("shortened_entry"):
        before = render.day_text(booking.person, bd.day)
        Entry.objects.filter(covered_by=bd).update(covered_by=None)
        e = bd.shortened_entry
        if e is not None and bd.original_start is not None:
            e.start, e.finish = bd.original_start, bd.original_finish
            e.save(update_fields=["start", "finish", "updated_at"])
        bd.delete()
        if render.day_text(booking.person, bd.day) != before:
            _touch(booking.person, bd.day, before=before)


def _after_apply(booking, days, base_url):
    flagged = [bd for bd in days if bd.placeholder]
    if flagged:
        _mail(notify.cost_to_check, booking.person, flagged, base_url)


# --- cancel ---------------------------------------------------------------

def request_cancel(user, booking, note="", base_url=""):
    if not access.is_self(user, booking.person):
        raise PermissionDenied("you can only cancel your own leave")
    with transaction.atomic():
        fresh = _reread(booking)
        if fresh.status != Booking.Status.APPROVED:
            raise LeaveError("status", "Only approved leave can be cancelled")
        if fresh.last_day < timezone.localdate():
            raise LeaveError("dates", "Leave in the past is cancelled by a manager")
        before = describe(fresh)
        fresh.status, fresh.cancel_requested_at, fresh.staff_note = Booking.Status.CANCEL_REQUESTED, timezone.now(), (note or "")[:300]
        fresh.reminded_at = None          # a new wait: the request's reminder does not stand for it
        fresh.save()
        audit.record_as(user, "leave.booking", fresh.person_id, {"booking": (before, describe(fresh))}, note="cancellation requested")
    booking.refresh_from_db()
    _mail(notify.cancel_requested, fresh, base_url)


def decide_cancel(user, booking, approve, note="", base_url=""):
    if not may_decide(user, booking):
        raise PermissionDenied("you don't manage this person")
    with transaction.atomic():
        fresh = _reread(booking)
        if fresh.status != Booking.Status.CANCEL_REQUESTED:
            raise LeaveError("status", "No cancellation is waiting on this booking")
        before = describe(fresh)
        if approve:
            _undo(fresh)
            fresh.status = Booking.Status.CANCELLED
        else:
            fresh.status = Booking.Status.APPROVED
        fresh.cancel_decided_by, fresh.cancel_decided_at, fresh.manager_note = user, timezone.now(), (note or "")[:300]
        fresh.save()
        audit.record_as(user, "leave.booking", fresh.person_id, {"booking": (before, describe(fresh))},
                        note="cancellation approved" if approve else "cancellation refused")
    booking.refresh_from_db()
    _mail(notify.cancel_decided, fresh, approve, base_url)


def cancel(user, booking, note="", base_url=""):
    """A manager cancels outright, past days included."""
    if not may_decide(user, booking):
        raise PermissionDenied("you don't manage this person")
    with transaction.atomic():
        fresh = _reread(booking)
        if fresh.status not in Booking.LIVE:
            raise LeaveError("status", "This booking is not live")
        before = describe(fresh)
        _undo(fresh)
        fresh.status, fresh.cancel_decided_by, fresh.cancel_decided_at, fresh.manager_note = Booking.Status.CANCELLED, user, timezone.now(), (note or "")[:300]
        fresh.save()
        audit.record_as(user, "leave.booking", fresh.person_id, {"booking": (before, describe(fresh))}, note="cancelled by a manager")
    booking.refresh_from_db()
    if not fresh.dates_only:        # a manager removing typed history: nothing to tell the person
        _mail(notify.cancel_decided, fresh, True, base_url)


# --- edit, override, recost -----------------------------------------------

def moves(booking, first, last, part, start, finish):
    """Whether an edit changes the booking's days or times (and so has its
    dates checked, the days it adds held to this leave year and the next,
    and the overlap checked)."""
    return (first, last, part, start, finish) != (booking.first_day, booking.last_day, booking.part, booking.start, booking.finish)


EDITABLE = ("type", "first", "last", "part", "start", "finish", "description", "paid")


def edit(user, booking, base_url="", costs=None, note="edited by a manager", **fields):
    if not may_decide(user, booking):
        raise PermissionDenied("you don't manage this person")
    unknown = set(fields) - set(EDITABLE)
    if unknown:
        raise ValueError(f"not editable: {sorted(unknown)}")
    with transaction.atomic():
        fresh = _reread(booking)
        if fresh.status not in (Booking.Status.APPROVED, Booking.Status.PENDING):
            raise LeaveError("status", "Only approved or pending leave can be edited")
        before_level = _trigger_before(fresh.person, fields.get("type", fresh.type), was=fresh)
        new_type = fields.get("type", fresh.type)
        first = fields.get("first", fresh.first_day)
        last = fields.get("last", fresh.last_day)
        part = fields.get("part", fresh.part)
        start = fields.get("start", fresh.start) if part == "times" else None
        finish = fields.get("finish", fresh.finish) if part == "times" else None
        relabel = (new_type.pk, first, last, part, start, finish) == (fresh.type_id, fresh.first_day, fresh.last_day, fresh.part, fresh.start, fresh.finish)
        if fresh.dates_only:
            if part != Booking.Part.WHOLE or costs:
                raise LeaveError("part", "A past schedule entry is whole days with no hours")
            _check_dates_only(new_type, first, last, part)
            _check_overlap(fresh.person, first, last, exclude=fresh)
        elif moves(fresh, first, last, part, start, finish):     # a type change on the same days is a correction, in any year
            _check_dates(fresh.person, first, last, part, start, finish, was=fresh)
            _check_overlap(fresh.person, first, last, exclude=fresh)
        before = describe(fresh)
        days = []
        if relabel:                    # only the label or the paid flag: nothing is re-costed, nothing is uncovered
            _set_labels(fresh, fields)
            fresh.save()
        else:
            was_active = fresh.is_active
            kept = {}
            if was_active:
                kept = {bd.day: (bd.cost_seconds, bd.override_note, bd.override_by_id)
                        for bd in BookingDay.objects.filter(booking=fresh, source=BookingDay.Source.OVERRIDE)}
                _undo(fresh)
            type_changed = new_type.pk != fresh.type_id
            fresh.type, fresh.first_day, fresh.last_day, fresh.part, fresh.start, fresh.finish = new_type, first, last, part, start, finish
            _set_labels(fresh, fields, type_changed)
            fresh.save()
            days = _apply(fresh) if was_active else []
            for bd in days:            # a manager's typed figure stands when the booking moves or grows
                if bd.day in kept:
                    bd.cost_seconds, bd.override_note, bd.override_by_id = kept[bd.day]
                    bd.source, bd.placeholder = BookingDay.Source.OVERRIDE, False
                    bd.save()
        typed = _type_costs(user, days or list(BookingDay.objects.filter(booking=fresh)), costs, "set when edited")
        reached, suffix = _trigger_after(fresh.person, before_level, fresh.dates_only)
        audit.record_as(user, "leave.booking", fresh.person_id, {"booking": (before, describe(fresh)), **typed}, note=note + suffix)
    booking.refresh_from_db()
    _trigger_mail(fresh.person, reached, base_url)
    _after_apply(fresh, days, base_url)


def _set_labels(booking, fields, type_changed=False):
    if "description" in fields:
        booking.description = (fields["description"] or "").strip()[:80]
    if type_changed or ("paid" in fields and booking.type.paid_choice):
        booking.paid = _paid_for(booking.type, fields.get("paid"))


def override_day(user, booking_day, seconds, note):
    with transaction.atomic():
        # Re-read inside the transaction: a stale instance must never
        # resurrect a day of a booking that has since been cancelled.
        booking_day = BookingDay.objects.select_related("booking__person").filter(pk=booking_day.pk).first()
        if booking_day is None or booking_day.booking.status not in Booking.ACTIVE:
            raise LeaveError("status", "This booking is no longer live")
        if not may_decide(user, booking_day.booking):
            raise PermissionDenied("you don't manage this person")
        if not (note or "").strip():
            raise ValueError("A reason is needed to override a day's cost")
        before = booking_day.cost_seconds
        booking_day.cost_seconds, booking_day.source, booking_day.placeholder = int(seconds), BookingDay.Source.OVERRIDE, False
        booking_day.override_by, booking_day.override_note = user, note.strip()[:300]
        booking_day.save()
        audit.record_as(user, "leave.booking", booking_day.booking.person_id,
                        {f"cost {booking_day.day.isoformat()}": (hours.fmt(before), hours.fmt(booking_day.cost_seconds))}, note=note.strip()[:300])


def _relink(bd):
    """A grid rewrite deletes and recreates the day's rows, so a timed day
    loses its shortened entry (SET_NULL) or its covered one. Find the new row
    again: a shift whose times are what the leave left of the shortened one
    is that shift, kept with its original times. Otherwise the shift set now
    is cut around the leave as booking it would (shortened, or covered when
    the leave is the whole of it)."""
    booking = bd.booking
    if Entry.objects.filter(covered_by=bd).exists():
        return
    if bd.original_start is not None:
        if bd.shortened_entry_id is not None:
            return
        left = _remaining(bd.original_start, bd.original_finish, booking.start, booking.finish)
        for e in Entry.objects.filter(person=booking.person, day=bd.day, kind=Entry.Kind.SHIFT, covered_by__isnull=True).order_by("position"):
            if (e.start, e.finish) == left:
                bd.shortened_entry = e
                bd.save(update_fields=["shortened_entry"])
                return
    _cut(booking, bd)


def recost(booking_day):
    """Re-cost a whole day from the rota; half-day, timed and overridden days
    keep their cost. Covers the day's entries either way (a timed day finds
    its shortened or covered shift again). Returns whether the figure
    changed."""
    booking = booking_day.booking
    if booking.part == Booking.Part.TIMES:
        _relink(booking_day)
        return False
    Entry.objects.filter(person=booking.person, day=booking_day.day, covered_by__isnull=True).update(covered_by=booking_day)
    if booking.part != Booking.Part.WHOLE or booking_day.source == BookingDay.Source.OVERRIDE:
        return False
    c = costing.cost(booking.person, booking.type, booking_day.day, "whole", include=booking_day)
    changed = c.seconds != booking_day.cost_seconds or booking_day.placeholder
    booking_day.cost_seconds, booking_day.source, booking_day.placeholder = c.seconds, c.source, c.placeholder
    booking_day.save(update_fields=["cost_seconds", "source", "placeholder"])
    return changed


def after_rota_write(person, day, base_url=""):
    """Called by entries._write after writing a day that has an active
    BookingDay. Covers the new entries, re-costs, flags managers when the
    cost changed (after the outermost commit), and returns the pks of the
    entries still visible."""
    bd = costing.active_day(person, day)
    if bd is None:
        return list(Entry.objects.filter(person=person, day=day).values_list("pk", flat=True))
    if recost(bd):
        _mail(notify.cost_to_check, person, [bd], base_url)
    return list(Entry.objects.filter(person=person, day=day, covered_by__isnull=True).values_list("pk", flat=True))
