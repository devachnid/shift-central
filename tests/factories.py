"""Short builders for the suite. Every default is a plausible receptionist."""

from datetime import date, time

from django.utils import timezone

from accounts.models import User
from leave.models import BankHoliday, Booking, LeaveType
from people.models import Allowance, Contract, Department, Person, Team, TeamManager
from shifts.models import Entry, GpSession

_next_id = iter(range(1000, 100000))


def make_team(name="Reception", **kw):
    team, _ = Team.objects.get_or_create(name=name, defaults=kw)
    return team


def make_person(**kw):
    kw.setdefault("hr_employee_id", next(_next_id))
    kw.setdefault("first_name", "Sam")
    kw.setdefault("last_name", "Patel")
    kw.setdefault("name", f"{kw['first_name']} {kw['last_name']}")
    kw.setdefault("email", f"{kw['first_name'].lower()}.{kw['hr_employee_id']}@example.org")
    if "team" not in kw:
        kw["team"] = make_team()
    kw.setdefault("start_date", date(2024, 1, 8))
    return Person.objects.create(**kw)


def make_user_for(person, **kw):
    user = User.objects.create_user(email=person.email, **kw)
    person.user = user
    person.save(update_fields=["user"])
    return user


def make_team_manager(person, team, granted_by=None):
    return TeamManager.objects.create(person=person, team=team, granted_by=granted_by)


def make_department(name="Reception PMC", colour="#2F6FB3", **kw):
    dept, _ = Department.objects.get_or_create(name=name, defaults={"colour": colour, **kw})
    return dept


def make_entry(person, day, **kw):
    kw.setdefault("kind", "shift")
    if kw["kind"] == "shift":
        kw.setdefault("start", time(8, 0))
        kw.setdefault("finish", time(16, 15))
    kw.setdefault("position", Entry.objects.filter(person=person, day=day).count())
    return Entry.objects.create(person=person, day=day, **kw)


def make_gp_session(person, day, part="AM", **kw):
    kw.setdefault("label", "Surgery")
    kw.setdefault("site", "AG")
    kw.setdefault("synced_at", timezone.now())
    return GpSession.objects.create(person=person, day=day, part=part, **kw)


def make_type(name="Holiday", **kw):
    row = LeaveType.objects.filter(name=name).first()
    if row is None:
        kw.setdefault("draws_from", "annual" if name == "Holiday" else "none")
        kw.setdefault("requestable", True)
        row = LeaveType.objects.create(name=name, **kw)
    return row


def make_booking(person, first, last=None, **kw):
    kw.setdefault("type", make_type(kw.pop("type_name", "Holiday")))
    kw.setdefault("part", "whole")
    kw.setdefault("status", "approved")
    return Booking.objects.create(person=person, first_day=first, last_day=last or first, **kw)


def make_sick(person, first, last=None, dates_only=False, **kw):
    """An approved Sick leave booking, the seeded type (so it counts as
    sickness); dates_only for a past schedule entry."""
    kw.setdefault("type", make_type("Sick leave", requestable=False, sickness=True))
    kw.setdefault("status", "approved")
    return Booking.objects.create(person=person, first_day=first, last_day=last or first, part="whole", dates_only=dates_only, **kw)


def make_bank_holiday(day, name="Bank holiday"):
    row, _ = BankHoliday.objects.get_or_create(day=day, defaults={"name": name})
    return row


def make_allowance(person, year, annual, bank_holiday, **kw):
    kw.setdefault("from_day", year)
    return Allowance.objects.create(person=person, leave_year=year, annual_hours=annual, bank_holiday_hours=bank_holiday, **kw)


def make_contract(person, weekly="37.5", base="22", steps=(), **kw):
    """A copy of a Practice HR contract: hours unless unit="sessions", from
    the person's start date, with leave terms of `base` days (weeks for
    sessions) and `steps` of (after_years, total). base=None is a contract
    with no terms, whose allowances are typed."""
    from decimal import Decimal
    sessions = kw.get("unit") == "sessions"
    kw.setdefault("hr_id", next(_next_id))
    kw.setdefault("unit", "hours")
    kw.setdefault("type_name", "Salaried GP" if sessions else "Reception")
    kw.setdefault("from_day", person.start_date)
    kw.setdefault("full_time_weekly", Decimal("8") if sessions else Decimal("37.5"))
    return Contract.objects.create(person=person, weekly_amount=Decimal(str(weekly)),
                                   leave_base=None if base is None else Decimal(str(base)),
                                   leave_steps=[[after, f"{Decimal(str(total)):.2f}"] for after, total in steps], **kw)


def client_for(person, **user_kw):
    """A test client signed in as the person: their existing login, else a
    new one made with `user_kw` (is_all_teams_manager=True and the like)."""
    from django.test import Client
    client = Client()
    client.force_login(person.user if person.user_id else make_user_for(person, **user_kw))
    return client


def make_open_shift(team=None, day=None, **kw):
    from datetime import timedelta

    from shifts.models import OpenShift
    kw.setdefault("start", time(9, 0))
    kw.setdefault("finish", time(13, 0))
    return OpenShift.objects.create(team=team or make_team(), day=day or (timezone.localdate() + timedelta(days=7)), **kw)


def make_claim(open_shift, person, **kw):
    from shifts.models import OpenShiftClaim
    return OpenShiftClaim.objects.create(open_shift=open_shift, person=person, **kw)


def make_push_device(person, endpoint=None, **kw):
    from messaging.models import PushDevice
    endpoint = endpoint or f"https://push.example.net/send/{next(_next_id)}"
    kw.setdefault("p256dh", "BNcPublic")
    kw.setdefault("auth", "authsecret")
    return PushDevice.objects.create(person=person, endpoint=endpoint, **kw)


def make_pattern(person, effective_from, days):
    """days: {weekday: (am, pm)} in Practice HR's unit, hours or sessions."""
    from people.models import WorkingPattern
    return WorkingPattern.objects.create(person=person, effective_from=effective_from,
                                         days={str(wd): [f"{am:.2f}", f"{pm:.2f}"] for wd, (am, pm) in sorted(days.items())})
