"""The statement shown on the profile and My leave, and its pop-ups: Adjust and Add hours change (managers)."""

from datetime import date

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from leave.forms import AdjustForm, HoursChangeForm
from leave.services import adjustments, balances, entitlement, leavers, notify, sick_pay, sickness, years
from people.models import Person
from people.services import access, profiles

REFRESH = {"refresh": True}


def _statement_for(person, text):
    """The statement for the ISO year asked for when it is the person's
    previous, current or next leave year; else the current year's, or the next year's when only that
    one has an allowance set (a new person, or the last weeks of a year)."""
    options = years.years_for(person)
    try:
        asked = date.fromisoformat(text or "")
    except ValueError:
        asked = None
    if asked in years.correctable(person):
        return balances.statement(person, asked)
    current = balances.statement(person, options[0])
    if current.missing:
        following = balances.statement(person, options[1])
        if not following.missing:
            return following
    return current


def statement_context(person, year_text, manages=False, in_dialog=False):
    """What _statement.html needs: the statement and the years to switch
    between (last year's too, which an adjustment can still correct)."""
    n = len(sickness.instances(person))
    statement = _statement_for(person, year_text)
    # Managers only (allowance spec, sections 7.3 and 8): the working behind each full-year figure the
    # contracts give, and no Add hours change for a year that is worked out from them.
    workings, from_contract = [], False
    if manages:
        data = entitlement.load([person])
        workings = [(s.row.from_day, *s.working) for s in entitlement.shown(person, [statement.year], data) if s.working]
        from_contract = entitlement.worked(person, statement.year, data).ok
    return {"statement": statement, "workings": workings, "hours_from_contract": from_contract,
            "person": person, "manages": manages, "in_dialog": in_dialog,
            "leaver_text": leavers.figure_text(leavers.figure(person)[1]) if person.end_date else "",
            "leaver_past": person.end_date is not None and person.end_date < timezone.localdate(),
            "sickness_count": n, "sickness_label": sickness.level_label(sickness.level(n)),
            "sick_pay": sick_pay.position(person),
            "year_options": [(y.isoformat(), years.label(y)) for y in years.correctable(person)]}


def _managed(request, pk):
    person = get_object_or_404(Person, pk=pk)
    if not access.can_manage(request.user, person):
        raise PermissionDenied
    return person


@login_required
def adjust(request, pk):
    person = _managed(request, pk)
    options = years.correctable(person)
    form = AdjustForm(request.POST or None, initial={"leave_year": options[1]})
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        if d["leave_year"] not in options:
            form.add_error("leave_year", "Choose one of the leave years listed")
        else:
            try:
                adjustments.add(request.user, person, d["leave_year"], d["account"], d["hours"], d["reason"])
                return JsonResponse(REFRESH)
            except ValueError as e:
                form.add_error(None, str(e))
    return render(request, "leave/adjust_dialog.html", {
        "person": person, "form": form, "years": options, "selected": request.POST.get("leave_year") or options[1].isoformat()})


@login_required
def hours_change(request, pk):
    person = _managed(request, pk)
    form = HoursChangeForm(request.POST or None, person=person)
    if request.method == "POST" and form.is_valid():
        d = form.cleaned_data
        try:
            profiles.add_hours_change(request.user, person, d["from_day"], d["weekly_hours"], d["days_per_week"],
                                      d["annual_hours"], d["bank_holiday_hours"], d["note"])
        except ValueError as e:
            form.add_error(None, str(e))
        else:
            s = balances.statement(person, years.year_of(person, d["from_day"]))
            if s.annual_remaining < 0:
                notify.negative_balance(person, s, request.build_absolute_uri("/"))
            return JsonResponse(REFRESH)
    return render(request, "leave/hours_change_dialog.html", {"person": person, "form": form})
