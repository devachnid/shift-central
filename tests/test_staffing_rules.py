"""Staffing rules: what a day needs, who sees and sets a rule, the settings
page, and the alerts the grid's API carries."""

import json
from datetime import date, time

import pytest
from django.core.exceptions import PermissionDenied
from django.test import Client

from leave.models import BankHoliday
from people.models import AuditEntry
from shifts.models import StaffingRule
from shifts.services import staffing
from tests.factories import make_department, make_entry, make_person, make_team, make_team_manager, make_user_for

pytestmark = pytest.mark.django_db
MON, TUE, SAT = date(2027, 3, 1), date(2027, 3, 2), date(2027, 3, 6)
TODAY = date(2027, 2, 1)


@pytest.fixture
def world():
    reception, nursing = make_team("Reception"), make_team("Nursing")
    boss = make_person(first_name="Boss", team=make_team("Management"))
    lead = make_person(first_name="Lead", team=reception)
    make_team_manager(lead, reception)
    return {"reception": reception, "nursing": nursing,
            "boss": make_user_for(boss, is_all_teams_manager=True), "lead": make_user_for(lead),
            "staff": make_user_for(make_person(first_name="Staff", team=reception)),
            "nina": make_person(first_name="Nina", team=reception), "omar": make_person(first_name="Omar", team=reception),
            "nurse": make_person(first_name="Nurse", team=nursing),
            "pmc": make_department("Reception PMC"), "ag": make_department("Reception AG")}


def _rule(**kw):
    kw.setdefault("kind", "working")
    return StaffingRule.objects.create(**kw)


def _said(world, days=(MON,), who="boss"):
    return staffing.alerts(world[who], list(days), today=TODAY)


def test_starting_by_counts_shifts_that_start_at_or_before_the_time(world):
    _rule(kind="start_by", department=world["pmc"], minimum=2, time=time(8, 0))
    make_entry(world["nina"], MON, start=time(8, 0), finish=time(16, 0), department=world["pmc"])
    make_entry(world["omar"], MON, start=time(8, 15), finish=time(16, 0), department=world["pmc"])
    make_entry(world["nurse"], MON, start=time(7, 30), finish=time(16, 0), department=world["ag"])      # the other site
    assert _said(world) == {"2027-03-01": ["Reception PMC: 1 of 2 starting by 08:00"]}
    make_entry(world["nurse"], MON, start=time(7, 0), finish=time(9, 0), department=world["pmc"])
    assert _said(world) == {}


def test_working_until_counts_shifts_that_end_at_or_after_the_time(world):
    _rule(kind="finish_at", department=world["ag"], minimum=1, time=time(18, 30))
    make_entry(world["nina"], MON, start=time(10, 0), finish=time(18, 0), department=world["ag"])
    assert _said(world) == {"2027-03-01": ["Reception AG: 0 of 1 working until 18:30"]}
    make_entry(world["omar"], MON, start=time(10, 30), finish=time(18, 30), department=world["ag"])
    assert _said(world) == {}


def test_working_that_day_counts_people_once_and_a_team_counts_its_people(world):
    _rule(team=world["reception"], minimum=2)
    make_entry(world["nina"], MON, start=time(8, 0), finish=time(12, 0))
    make_entry(world["nina"], MON, start=time(13, 0), finish=time(17, 0))        # the same person twice
    make_entry(world["nurse"], MON)                                               # another team
    assert _said(world) == {"2027-03-01": ["Reception: 1 of 2 working"]}
    make_entry(world["omar"], MON)
    assert _said(world) == {}


def test_team_and_department_together_count_that_teams_shifts_in_that_department(world):
    _rule(team=world["reception"], department=world["pmc"], minimum=1)
    make_entry(world["nina"], MON, department=world["ag"])
    make_entry(world["nurse"], MON, department=world["pmc"])
    assert _said(world) == {"2027-03-01": ["Reception · Reception PMC: 0 of 1 working"]}


def test_present_all_through_finds_the_gap_and_says_when(world):
    _rule(kind="throughout", team=world["reception"], minimum=1, time=time(8, 0), until=time(18, 30))
    make_entry(world["nina"], MON, start=time(8, 0), finish=time(13, 0))
    make_entry(world["omar"], MON, start=time(13, 30), finish=time(18, 30))
    assert _said(world) == {"2027-03-01": ["Reception: 0 of 1 all through 08:00 to 18:30 (short at 13:00)"]}
    make_entry(world["nina"], MON, start=time(13, 0), finish=time(13, 30))
    assert _said(world) == {}


def test_home_working_counts_only_when_the_rule_says_so(world):
    rule = _rule(team=world["reception"], minimum=1)
    make_entry(world["nina"], MON, wfh=True)
    assert _said(world) == {"2027-03-01": ["Reception: 0 of 1 working"]}
    StaffingRule.objects.filter(pk=rule.pk).update(count_wfh=True)
    assert _said(world) == {}


def test_comments_and_shifts_under_approved_leave_do_not_count(world):
    from tests.factories import make_booking
    _rule(team=world["reception"], minimum=1)
    make_entry(world["nina"], MON, kind="comment", text="training")
    make_entry(world["omar"], MON)
    assert _said(world) == {}
    from leave.models import BookingDay
    from shifts.models import Entry
    day = BookingDay.objects.create(booking=make_booking(world["omar"], MON, MON, status="approved"), day=MON)
    Entry.objects.filter(person=world["omar"], day=MON).update(covered_by=day)     # as approving the leave does
    assert _said(world) == {"2027-03-01": ["Reception: 0 of 1 working"]}


def test_only_the_rules_weekdays_never_a_bank_holiday_a_past_day_or_a_rule_switched_off(world):
    rule = _rule(team=world["reception"], minimum=1)
    assert set(_said(world, [MON, TUE, SAT])) == {"2027-03-01", "2027-03-02"}        # Saturday is not one of its days
    BankHoliday.objects.create(day=TUE, name="A bank holiday")
    assert set(_said(world, [MON, TUE])) == {"2027-03-01"}
    assert staffing.alerts(world["boss"], [MON, TUE], today=TUE) == {}                # Monday has gone; Tuesday is the holiday
    StaffingRule.objects.filter(pk=rule.pk).update(active=False)
    assert _said(world) == {}


def test_who_sees_which_rules(world):
    _rule(team=world["reception"], minimum=1)
    _rule(team=world["nursing"], minimum=1)
    _rule(department=world["pmc"], minimum=1)
    assert len(_said(world)["2027-03-01"]) == 3
    assert sorted(_said(world, who="lead")["2027-03-01"]) == ["Reception PMC: 0 of 1 working", "Reception: 0 of 1 working"]
    assert _said(world, who="staff") == {}


def test_a_team_manager_sets_rules_for_their_own_teams_only(world):
    lead, boss = world["lead"], world["boss"]
    mine = staffing.save(lead, None, kind="working", team=world["reception"], minimum=2)
    assert AuditEntry.objects.filter(model="shifts.staffingrule", object_id=mine.pk).count() == 1
    with pytest.raises(PermissionDenied):
        staffing.save(lead, None, kind="working", team=world["nursing"], minimum=1)
    with pytest.raises(PermissionDenied):
        staffing.save(lead, None, kind="working", department=world["pmc"], minimum=1)
    with pytest.raises(PermissionDenied):
        staffing.save(lead, mine, team=world["nursing"])                             # cannot move it away either
    theirs = staffing.save(boss, None, kind="working", department=world["pmc"], minimum=1)
    with pytest.raises(PermissionDenied):
        staffing.remove(lead, theirs)
    staffing.remove(lead, mine)
    assert list(StaffingRule.objects.all()) == [theirs]


def _client(user):
    c = Client()
    c.force_login(user)
    return c


def _form(world, **kw):
    data = {"team": world["reception"].pk, "department": "", "kind": "start_by", "minimum": "2", "time": "08:00", "until": "",
            "weekdays": ["0", "1", "2", "3", "4"], "active": "on", "note": "Opening"}
    data.update(kw)
    return data


def test_the_settings_page_adds_edits_and_deletes(world):
    c = _client(world["boss"])
    r = c.post("/settings/staffing-rules/add/", _form(world))
    assert r.status_code == 200 and r.json() == {"redirect": "/settings/staffing-rules/"}, r.content
    rule = StaffingRule.objects.get()
    assert (rule.kind, rule.minimum, rule.time, rule.weekdays, rule.count_wfh, rule.active) == ("start_by", 2, time(8, 0), "01234", False, True)
    page = c.get("/settings/staffing-rules/").content.decode()
    assert "At least 2 starting by 08:00" in page and "Mon to Fri" in page and "Opening" in page
    assert 'value="08:00"' in c.get(f"/settings/staffing-rules/{rule.pk}/edit/").content.decode()
    c.post(f"/settings/staffing-rules/{rule.pk}/edit/", _form(world, kind="working", weekdays=["5"], count_wfh="on"))
    rule.refresh_from_db()
    assert (rule.kind, rule.time, rule.weekdays, rule.count_wfh) == ("working", None, "5", True)
    c.post(f"/settings/staffing-rules/{rule.pk}/delete/")
    assert not StaffingRule.objects.exists()
    log = c.get("/activity/").content.decode()
    assert "Staffing rule" in log and "Reception: at least 2 starting by 08:00, Mon to Fri Opening" in log


def test_the_form_asks_for_what_the_rule_needs(world):
    c = _client(world["boss"])
    for data, said in ((_form(world, team=""), "Choose a team, a department or both."),
                       (_form(world, time=""), "Enter the time."),
                       (_form(world, kind="throughout"), "Enter the time it runs to."),
                       (_form(world, kind="throughout", until="07:00"), "This must be after the first time."),
                       (_form(world, weekdays=[]), "This field is required.")):
        r = c.post("/settings/staffing-rules/add/", data)
        assert said in r.content.decode(), said
    assert not StaffingRule.objects.exists()


def test_a_team_manager_is_offered_their_teams_and_cannot_reach_another_rule(world):
    c = _client(world["lead"])
    page = c.get("/settings/staffing-rules/add/").content.decode()
    teams = page[page.index('id="id_team"'):page.index('id="id_department"')]
    assert "Reception</option>" in teams and "Nursing</option>" not in teams and "Any team" not in teams
    assert "Select a valid choice" in c.post("/settings/staffing-rules/add/", _form(world, team=world["nursing"].pk)).content.decode()
    other = _rule(team=world["nursing"], minimum=1)
    assert c.get(f"/settings/staffing-rules/{other.pk}/edit/").status_code == 403
    assert c.post(f"/settings/staffing-rules/{other.pk}/delete/").status_code == 403
    assert "At least 1 working" not in c.get("/settings/staffing-rules/").content.decode()       # not theirs to see either
    assert _client(world["staff"]).get("/settings/staffing-rules/").status_code == 403


def test_the_window_carries_the_alerts_and_a_save_answers_with_the_days_it_wrote(world, monkeypatch):
    from django.utils import timezone
    monkeypatch.setattr(timezone, "localdate", lambda *a, **k: TODAY)
    _rule(team=world["reception"], minimum=1)
    c = _client(world["boss"])
    body = c.get("/rota/api/window/?from=2027-03-01&weeks=1&name=Nurse").json()            # the filter hides Reception; the alert stays
    assert body["alerts"]["2027-03-01"] == ["Reception: 0 of 1 working"] and "2027-03-06" not in body["alerts"]
    r = c.post("/rota/api/cell/", data=json.dumps({"person": world["nina"].pk, "day": "2027-03-01", "text": "08:00-16:00"}),
               content_type="application/json")
    assert r.json()["alerts"] == {"2027-03-01": []}                                          # in order now: cleared
    r = c.post("/rota/api/clear/", data=json.dumps({"cells": [[world["nina"].pk, "2027-03-01"]]}), content_type="application/json")
    assert r.json()["alerts"] == {"2027-03-01": ["Reception: 0 of 1 working"]}
    assert _client(world["staff"]).get("/rota/api/window/?from=2027-03-01").json()["alerts"] == {}
