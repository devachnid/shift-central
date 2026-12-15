"""Staffing rules in Settings: the list, with add and edit pop-ups that
answer with a redirect to the list. Managers only; a team manager sees and
changes the rules for their own teams (shifts.services.staffing)."""

from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from people.services import access
from shifts.forms import StaffingRuleForm
from shifts.models import StaffingRule
from shifts.services import staffing

LIST = "/settings/staffing-rules/"


@login_required
@access.manager_required
def index(request):
    rows = [{"rule": r, "can_edit": staffing.can_edit(request.user, r)} for r in staffing.visible(request.user)]
    return render(request, "shifts/staffing_rules.html", {"page_title": "Staffing rules", "rows": rows})


def _dialog(request, row=None):
    if row is not None and not staffing.can_edit(request.user, row):
        raise PermissionDenied
    form = StaffingRuleForm(request.POST or None, user=request.user, row=row)
    if request.method == "POST" and form.is_valid():
        staffing.save(request.user, row, **form.fields_for_save())
        return JsonResponse({"redirect": LIST})
    return render(request, "shifts/staffing_rule_dialog.html", {"form": form, "row": row})


@login_required
@access.manager_required
def add(request):
    return _dialog(request)


@login_required
@access.manager_required
def edit(request, pk):
    return _dialog(request, get_object_or_404(StaffingRule, pk=pk))


@login_required
@access.manager_required
@require_POST
def delete(request, pk):
    staffing.remove(request.user, get_object_or_404(StaffingRule, pk=pk))
    return redirect(LIST)
