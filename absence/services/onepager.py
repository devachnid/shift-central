"""REP-04: the sickness one-pager. Practice totals, then each team, then
each person: instances in the rolling six months as at the range's end,
time off sick inside the range in days and hours, the longest instance
and whether it was long, the trigger level. Dates-only entries count
their days; they have no hours. Last, the entries themselves for everyone
at a trigger, and for the one person the report is narrowed to: a count
alone does not say when the absences were."""

from dataclasses import dataclass

from django.db.models import Sum
from django.utils import timezone

from leave.models import Booking, BookingDay
from leave.services import hours, sick_pay, sickness
from people.services import access


@dataclass
class Totals:
    name: str
    people: int = 0
    instances: int = 0
    days: int = 0
    seconds: int = 0
    trigger_1: int = 0
    trigger_2: int = 0
    trigger_3: int = 0


@dataclass
class PersonRow:
    person: object
    team: str
    instances: int
    days: int
    seconds: int
    longest: int
    long: bool
    trigger: str
    level: int
    sick_pay: object = None    # leave.services.sick_pay.position as at the range's end; None with no scheme

    @property
    def full_left(self):
        return left_text(self.sick_pay, "full")

    @property
    def half_left(self):
        return left_text(self.sick_pay, "half")


@dataclass
class Episode:
    person: object
    booking: object
    days: int
    seconds: object        # None for a dates-only entry, which has no hours
    counted: bool          # one of the instances behind the trigger
    in_range: bool
    long: bool
    pay: object = None         # leave.services.sick_pay.split for the entry; None with no scheme

    @property
    def pay_text(self):
        return pay_text(self.pay)


def _people(user, start, end, team=None, person=None):
    people = access.managed_people(user).filter(start_date__lte=end).exclude(end_date__lt=start)
    if team is not None:
        people = people.filter(team=team)
    if person is not None:
        people = people.filter(pk=person.pk)
    return list(people.select_related("team").order_by("team__display_order", "team__name", "last_name", "first_name"))


def _in_range(booking, start, end):
    return (min(booking.last_day, end) - max(booking.first_day, start)).days + 1


def _episodes(person, start, end, as_at):
    """The person's sickness entries behind the figures: the instances in
    the rolling six months and the entries inside the range, oldest first."""
    counted = sickness.instances(person, as_at)
    in_range = list(Booking.objects.filter(person=person, status__in=Booking.ACTIVE, type__sickness=True,
                                           first_day__lte=end, last_day__gte=start).select_related("type"))
    counted_ids, range_ids = {b.pk for b in counted}, {b.pk for b in in_range}
    entries = sorted({b.pk: b for b in counted + in_range}.values(), key=lambda b: (b.first_day, b.pk))
    cost = dict(BookingDay.objects.filter(booking__in=entries).values_list("booking").annotate(t=Sum("cost_seconds")))
    taken = sick_pay.shares(person)
    out = []
    for b in entries:
        seconds = None if b.dates_only else (cost.get(b.pk) or 0)     # the whole entry, as its two dates are
        pay = None if taken is None else sick_pay.split(taken, b.pk, sick_pay.day_seconds(person, b.first_day))
        out.append(Episode(person, b, (b.last_day - b.first_day).days + 1, seconds, b.pk in counted_ids, b.pk in range_ids, sickness.is_long(b), pay))
    return out


def _row(person, start, end):
    in_range = list(Booking.objects.filter(person=person, status__in=Booking.ACTIVE, type__sickness=True, first_day__lte=end, last_day__gte=start))
    days = sum(_in_range(b, start, end) for b in in_range)
    seconds = BookingDay.objects.filter(booking__in=in_range, day__range=(start, end)).aggregate(t=Sum("cost_seconds"))["t"] or 0
    longest = max(((b.last_day - b.first_day).days + 1 for b in in_range), default=0)
    as_at = min(end, timezone.localdate())          # a range that runs into the future is read as at today
    level = sickness.level_for(person, as_at)
    return PersonRow(person, person.team.name if person.team else "—", len(sickness.instances(person, as_at)), days, seconds, longest,
                     longest >= sickness.LONG_DAYS, sickness.level_label(level), level, sick_pay.position(person, as_at))


def _add(t, r, instances):
    t.people += 1
    t.instances += instances
    t.days += r.days
    t.seconds += r.seconds
    if r.level == 1:
        t.trigger_1 += 1
    elif r.level == 2:
        t.trigger_2 += 1
    elif r.level == 3:
        t.trigger_3 += 1


def summary(user, start, end, team=None, person=None):
    """`team`, one of the viewer's: only its people, its totals at the top.
    `person`, one of the viewer's: only them, and every entry of theirs."""
    practice, teams, people, episodes = Totals(person.name if person else team.name if team else "Practice"), {}, [], []
    as_at = min(end, timezone.localdate())
    for p in _people(user, start, end, team, person):
        r = _row(p, start, end)
        people.append(r)
        if r.level or person is not None:
            episodes += _episodes(p, start, end, as_at)
        in_range = Booking.objects.filter(person=p, status__in=Booking.ACTIVE, type__sickness=True, first_day__lte=end, last_day__gte=start).count()
        _add(practice, r, in_range)
        _add(teams.setdefault(r.team, Totals(r.team)), r, in_range)
    return {"practice": practice, "teams": list(teams.values()), "people": people, "episodes": episodes}


def left_text(position, name):
    """Days of full or half pay left, out of what the scheme gives: "17.7 of
    21.7". Hours when the average day is not known; "" with no scheme."""
    if position is None:
        return ""
    part = position[name]
    if not position["known"]:
        return f"{hours.fmt(part['left'])} of {hours.fmt(part['most'])}"
    return f"{part['left_days']} of {part['most_days']}"


def pay_text(pay):
    """How an entry is paid: "full pay 21.7 days · half pay 8.3 days from 3
    Feb 2026". "" with no scheme."""
    if pay is None:
        return ""
    def amount(part):
        return hours.fmt(part["seconds"]) if part["days"] is None else f"{part['days']} day{'' if part['days'] == '1' else 's'}"
    bits = []
    if pay["full"]["seconds"]:
        bits.append(f"full pay {amount(pay['full'])}")
    for name, label in (("half", "half pay"), ("none", "statutory sick pay only")):
        if pay[name]["seconds"]:
            bits.append(f"{label} {amount(pay[name])} from {pay[name]['from']:%-d %b %Y}")
    return " · ".join(bits)


def _totals_row(t):
    return [t.name, t.people, t.instances, t.days, hours.fmt(t.seconds), t.trigger_1, t.trigger_2, t.trigger_3]


def sections(data):
    """The three tables as text, for the PDF and the Excel alike."""
    head = ["", "People", "Instances in range", "Days off sick", "Hours off sick", "Trigger 1", "Trigger 2", "Trigger 3+"]
    return [(data["practice"].name, head, [_totals_row(data["practice"])]),
            ("Teams", head, [_totals_row(t) for t in data["teams"]]),
            ("People", ["Name", "Team", "Instances (rolling six months)", "Days off sick", "Hours off sick", "Longest instance (days)", "Trigger",
                        "Full pay left (days)", "Half pay left (days)"],
             [[r.person.name, r.team, r.instances, r.days, hours.fmt(r.seconds), f"{r.longest}{' (long)' if r.long else ''}", r.trigger,
               r.full_left, r.half_left] for r in data["people"]]),
            ("Entries", ["Name", "First day", "Last day", "Days", "Hours", "Type", "In the rolling six months", "In the range", "Sick pay"],
             [[e.person.name, f"{e.booking.first_day:%-d %b %Y}", f"{e.booking.last_day:%-d %b %Y}", f"{e.days}{' (long)' if e.long else ''}",
               "" if e.seconds is None else hours.fmt(e.seconds), e.booking.type.name, "Yes" if e.counted else "", "Yes" if e.in_range else "", e.pay_text]
              for e in data["episodes"]])]
