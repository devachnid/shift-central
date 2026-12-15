"""Staffing rules (shifts.models.StaffingRule) and the alerts they raise on
the grid: which rules a manager sees and may change, and which days in a
window fall short of one.

What counts towards a rule is a shift on the rota that day: not a comment,
not a shift hidden under approved time off, and not one worked from home
unless the rule says so. A person counts once however many shifts they
have. A GP's sessions are not shifts and are not counted.

A rule is checked on its weekdays from today on, and never on a bank
holiday: a day already gone cannot be put right, and the practice is shut
on a bank holiday."""

from django.core.exceptions import PermissionDenied
from django.db.models import Q
from django.utils import timezone

from leave.models import BankHoliday
from people.services import access, audit
from shifts.models import Entry, StaffingRule

Kind = StaffingRule.Kind


def visible(user):
    """The rules whose alerts the user sees: every rule for an all-teams
    manager; for a team manager the rules for their teams and the ones for a
    department alone, which are nobody's team in particular; none for staff."""
    rows = StaffingRule.objects.select_related("team", "department")
    if access.is_all_teams(user):
        return rows
    if not access.is_manager(user):
        return rows.none()
    return rows.filter(Q(team__isnull=True) | Q(team__in=access.managed_teams(user)))


def _may_set(user, team):
    if access.is_all_teams(user):
        return True
    return team is not None and access.managed_teams(user).filter(pk=team.pk).exists()


def can_edit(user, rule):
    """An all-teams manager changes any rule; a team manager only a rule
    for a team they manage."""
    return _may_set(user, rule.team)


def _describe(rule):
    days = rule.weekday_names
    return " ".join(x for x in (f"{rule.scope}: {rule.requirement}, {days}", "(counting home working)" if rule.count_wfh else "",
                                "" if rule.active else "(off)", rule.note) if x)


def save(user, rule, **fields):
    """Create (rule=None) or change a rule, audited. The form has checked
    the figures; who may is checked here, on the rule as it would be saved
    and, for a change, as it stands."""
    new = rule is None
    if new:
        rule = StaffingRule(created_by=user)
    elif not can_edit(user, rule):
        raise PermissionDenied("you can change rules for your own teams only")
    if not _may_set(user, fields.get("team", rule.team)):       # before the rule is touched
        raise PermissionDenied("you can set rules for your own teams only")
    before = "" if new else _describe(rule)
    for name, value in fields.items():
        setattr(rule, name, value)
    rule.save()
    audit.record(user, rule, {"staffing rule": (before, _describe(rule))})
    return rule


def remove(user, rule):
    if not can_edit(user, rule):
        raise PermissionDenied("you can remove rules for your own teams only")
    audit.record(user, rule, {"staffing rule": (_describe(rule), "")})
    rule.delete()


def _lowest(spans, start, end):
    """The fewest people on shift at any moment from start to end, and the
    first time it is that few. spans is one (start, finish) per shift with
    its person."""
    points = sorted({start, *(t for _, s, f in spans for t in (s, f) if start < t < end)})
    low, at = None, start
    for t in points:
        here = len({p for p, s, f in spans if s <= t < f})
        if low is None or here < low:
            low, at = here, t
    return low or 0, at


def _check(rule, shifts):
    """(how many the day has, a sentence) when the day falls short, else None."""
    mine = [e for e in shifts
            if (rule.team_id is None or e.person.team_id == rule.team_id)
            and (rule.department_id is None or e.department_id == rule.department_id)
            and (rule.count_wfh or not e.wfh)]
    if rule.kind == Kind.START_BY:
        have, what = len({e.person_id for e in mine if e.start <= rule.time}), f"starting by {rule.time:%H:%M}"
    elif rule.kind == Kind.FINISH_AT:
        have, what = len({e.person_id for e in mine if e.finish >= rule.time}), f"working until {rule.time:%H:%M}"
    elif rule.kind == Kind.THROUGHOUT:
        have, at = _lowest([(e.person_id, e.start, e.finish) for e in mine], rule.time, rule.until)
        what = f"all through {rule.time:%H:%M} to {rule.until:%H:%M} (short at {at:%H:%M})"
    else:
        have, what = len({e.person_id for e in mine}), "working"
    if have >= rule.minimum:
        return None
    return f"{rule.scope}: {have} of {rule.minimum} {what}"


def alerts(user, days, today=None):
    """{ISO day: [sentence, ...]} for each of `days` that a rule the user
    sees applies to and that falls short of it. A day with nothing to say is
    left out. Three queries however many days and rules."""
    today = today or timezone.localdate()
    days = [d for d in days if d >= today]
    rules = [r for r in visible(user) if r.active] if days else []
    if not rules:
        return {}
    holidays = set(BankHoliday.objects.filter(day__in=days).values_list("day", flat=True))
    by_day = {}
    for e in (Entry.objects.filter(day__in=days, kind=Entry.Kind.SHIFT, covered_by__isnull=True,
                                   start__isnull=False, finish__isnull=False).select_related("person")):
        by_day.setdefault(e.day, []).append(e)
    out = {}
    for day in days:
        if day in holidays:
            continue
        for rule in rules:
            if str(day.weekday()) not in rule.weekdays:
                continue
            said = _check(rule, by_day.get(day, []))
            if said:
                out.setdefault(day.isoformat(), []).append(said)
    return out
