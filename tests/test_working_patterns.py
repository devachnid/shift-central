"""PAT-09: working patterns are read from Practice HR, and a day of leave
costs the pattern while the rota for its week is not set."""

import json
from datetime import date, time
from decimal import Decimal
from pathlib import Path

import pytest

from leave.models import Booking
from leave.services import bookings, costing
from people.models import Person, WorkingPattern
from people.services import hr_sync, patterns
from tests.factories import (make_allowance, make_entry, make_gp_session, make_pattern, make_person, make_team,
                             make_team_manager, make_type, make_user_for)

pytestmark = pytest.mark.django_db
FIXTURE = Path(__file__).parent / "fixtures" / "hr_people.json"
MON = date(2027, 8, 9)            # a Monday, in a week with no rota
TUE_TO_FRI = {wd: (1, 1) for wd in (1, 2, 3, 4)}          # a GP's sessions: two a day
SESSION = 15000                   # 4 h 10 min


def _day(n):
    return date(2027, 8, 9 + n)


# --- costing ---------------------------------------------------------------

def test_a_gp_week_costs_two_sessions_on_the_days_worked_and_nothing_on_the_day_off():
    doc = make_person(is_gp=True)
    make_pattern(doc, date(2026, 4, 1), TUE_TO_FRI)
    costs = bookings.preview(doc, make_type("Holiday"), MON, _day(4), "whole")
    assert [c.seconds for c in costs] == [0, 2 * SESSION, 2 * SESSION, 2 * SESSION, 2 * SESSION]      # 8 h 20 min
    assert {c.source for c in costs} == {"pattern"}
    assert not any(c.placeholder for c in costs)          # a GP's pattern figure is final: nothing to check


def test_a_gp_half_day_is_the_patterns_own_half():
    doc = make_person(is_gp=True)
    make_pattern(doc, date(2026, 4, 1), {1: (1, 0), 2: (1, 1)})
    holiday = make_type("Holiday")
    assert costing.cost(doc, holiday, _day(1), "am").seconds == SESSION
    assert costing.cost(doc, holiday, _day(1), "pm").seconds == 0
    assert costing.cost(doc, holiday, _day(2), "pm").seconds == SESSION


def test_a_gps_pattern_is_the_cost_whatever_the_gp_rota_holds():
    """The GP rota is built around approved leave, so once it is published it
    shows no session on the day off: it cannot say what the day cost."""
    doc = make_person(is_gp=True)
    make_pattern(doc, date(2026, 4, 1), TUE_TO_FRI)
    make_gp_session(doc, _day(1), "AM")                                             # Tuesday: one session published
    make_gp_session(doc, MON, "AM")                                                 # and one on a day the pattern leaves out
    holiday = make_type("Holiday")
    assert costing.cost(doc, holiday, _day(1), "whole").seconds == 2 * SESSION
    assert costing.cost(doc, holiday, _day(2), "whole").seconds == 2 * SESSION      # Wednesday: none published, still two
    assert costing.cost(doc, holiday, MON, "whole").seconds == 0


def test_editing_a_gps_booking_after_the_rota_is_published_keeps_its_cost(all_teams_user):
    doc = make_person(is_gp=True)
    make_pattern(doc, date(2026, 4, 1), TUE_TO_FRI)
    make_allowance(doc, date(2027, 1, 1), 200, 0)
    holiday = make_type("Holiday")
    booking = bookings.book(all_teams_user, doc, holiday, _day(2), _day(2), Booking.Part.WHOLE)
    make_gp_session(doc, _day(1), "AM")             # the rota is published around the Wednesday off
    make_gp_session(doc, _day(4), "PM")
    bookings.edit(all_teams_user, booking, last=_day(3))
    assert [bd.cost_seconds for bd in booking.booking_days.order_by("day")] == [2 * SESSION, 2 * SESSION]


def test_a_gp_with_no_pattern_costs_the_published_sessions_as_before():
    doc = make_person(is_gp=True)
    make_gp_session(doc, _day(1), "AM")
    c = costing.cost(doc, make_type("Holiday"), _day(1), "whole")
    assert (c.seconds, c.source) == (SESSION, "rota")


def test_a_gp_with_no_pattern_costs_nothing_as_before():
    doc = make_person(is_gp=True)
    c = costing.cost(doc, make_type("Holiday"), _day(1), "whole")
    assert (c.seconds, c.source, c.placeholder) == (0, "none", False)


def test_someone_on_hours_costs_the_patterns_day_and_is_flagged_to_check():
    sam = make_person(weekly_hours=Decimal("30"), days_per_week=5)
    make_allowance(sam, date(2027, 1, 1), 138, 48)
    make_pattern(sam, date(2026, 4, 1), {0: (4, 3.5), 1: (4, 3.5), 2: (4, 0)})
    holiday = make_type("Holiday")
    mon = costing.cost(sam, holiday, MON, "whole")
    assert (mon.seconds, mon.source, mon.placeholder, mon.hours_known) == (27000, "pattern", True, True)     # 7 h 30 min, not the 6 h average
    assert costing.cost(sam, holiday, MON, "pm").seconds == 12600                   # the afternoon's 3 h 30 min, not half the day
    thu = costing.cost(sam, holiday, _day(3), "whole")
    assert (thu.seconds, thu.source, thu.placeholder) == (0, "pattern", False)      # not worked: nothing to check


def test_someone_on_hours_with_no_pattern_keeps_the_average_day():
    sam = make_person(weekly_hours=Decimal("30"), days_per_week=5)
    c = costing.cost(sam, make_type("Holiday"), MON, "whole")
    assert (c.seconds, c.source, c.placeholder) == (6 * 3600, "placeholder", True)


def test_a_pattern_needs_no_weekly_hours_or_days_per_week():
    sam = make_person()
    make_pattern(sam, date(2026, 4, 1), {0: (4, 4)})
    c = costing.cost(sam, make_type("Holiday"), MON, "whole")
    assert (c.seconds, c.hours_known) == (8 * 3600, True)


def test_the_rota_wins_once_the_week_has_one():
    sam = make_person(weekly_hours=Decimal("30"), days_per_week=5)
    make_pattern(sam, date(2026, 4, 1), {0: (4, 3.5), 1: (4, 3.5)})
    make_entry(sam, MON, start=time(9), finish=time(13), break_minutes=0)
    holiday = make_type("Holiday")
    assert costing.cost(sam, holiday, MON, "whole").seconds == 4 * 3600
    tue = costing.cost(sam, holiday, _day(1), "whole")
    assert (tue.seconds, tue.source) == (0, "none")


def test_the_version_in_force_on_the_day_is_the_one_used():
    doc = make_person(is_gp=True)
    make_pattern(doc, date(2026, 4, 1), {0: (1, 1)})
    make_pattern(doc, date(2027, 8, 10), {0: (1, 0), 1: (1, 1)})
    holiday = make_type("Holiday")
    assert costing.cost(doc, holiday, MON, "whole").seconds == 2 * SESSION                  # 9 Aug: the old version
    assert costing.cost(doc, holiday, date(2027, 8, 16), "whole").seconds == SESSION        # the Monday after: the new one
    assert costing.cost(doc, holiday, date(2026, 3, 30), "whole").seconds == 0              # before any version: none in force


def test_a_booking_stores_the_pattern_cost_and_flags_only_those_on_hours(all_teams_user):
    doc = make_person(is_gp=True)
    make_pattern(doc, date(2026, 4, 1), TUE_TO_FRI)
    make_allowance(doc, date(2027, 1, 1), 200, 0)
    booking = bookings.book(all_teams_user, doc, make_type("Holiday"), MON, _day(4), Booking.Part.WHOLE)
    stored = [(bd.cost_seconds, bd.source, bd.placeholder) for bd in booking.booking_days.order_by("day")]
    assert stored == [(0, "pattern", False)] + [(2 * SESSION, "pattern", False)] * 4


def test_a_later_pattern_does_not_recost_a_booking(all_teams_user):
    doc = make_person(is_gp=True)
    make_pattern(doc, date(2026, 4, 1), TUE_TO_FRI)
    make_allowance(doc, date(2027, 1, 1), 200, 0)
    booking = bookings.book(all_teams_user, doc, make_type("Holiday"), _day(1), _day(1), Booking.Part.WHOLE)
    patterns.copy(doc, [{"effective_from": date(2026, 4, 1), "days": {"1": ["1.00", "0.00"]}}])
    assert booking.booking_days.get().cost_seconds == 2 * SESSION


# --- the screens -------------------------------------------------------------

def _doc_and_their_manager(client):
    team = make_team("GPs")
    lead = make_person(first_name="Lead", team=team)
    make_team_manager(lead, team)
    client.force_login(make_user_for(lead))
    return make_person(first_name="Doc", team=team, is_gp=True)


def test_the_dialog_says_where_the_figure_came_from(client):
    doc = _doc_and_their_manager(client)
    make_pattern(doc, date(2026, 4, 1), TUE_TO_FRI)
    make_allowance(doc, date(2027, 1, 1), 200, 0)
    holiday = make_type("Holiday")
    body = client.post("/time-off/add/", {"person": doc.pk, "type": holiday.pk, "first_day": MON.isoformat(),
                                          "last_day": _day(1).isoformat(), "part": "whole", "preview": "1"}).content.decode()
    assert "not worked on the working pattern" in body and ">working pattern</td>" in body and "no rota yet" not in body
    assert 'placeholder="8 h 20 min"' in body and "average day" not in body


def test_the_profile_shows_the_pattern_read_from_practice_hr(client):
    doc = _doc_and_their_manager(client)
    assert "none in Practice HR" in client.get(f"/staff/{doc.pk}/profile/?tab=hours").content.decode()
    make_pattern(doc, date(2026, 4, 1), TUE_TO_FRI)
    body = client.get(f"/staff/{doc.pk}/profile/?tab=hours").content.decode()
    assert "Tue 8 h 20 min, Wed 8 h 20 min, Thu 8 h 20 min, Fri 8 h 20 min: 33 h 20 min a week" in body
    assert "from Practice HR, from 1 Apr 2026" in body


# --- reading them from Practice HR -------------------------------------------

GP_WEEK = [{"effective_from": "2026-04-01",
            "days": [{"weekday": wd, "am": "1.00", "pm": "1.00"} for wd in (1, 2, 3, 4)]}]


class Feed:
    """Practice HR's people feed, with `patterns` on the records named."""
    def __init__(self, sent=None):
        self.sent = sent or {}

    def people(self):
        records = json.loads(FIXTURE.read_text())["people"]
        for record in records:
            if record["id"] in self.sent:
                record["patterns"] = self.sent[record["id"]]
        return records


def test_the_sync_copies_each_persons_patterns():
    run = hr_sync.sync(Feed({3: GP_WEEK, 1: []}))
    assert run.ok and run.message == ""
    row = Person.objects.get(hr_employee_id=3).patterns.get()
    assert row.effective_from == date(2026, 4, 1)
    assert row.days == {str(wd): ["1.00", "1.00"] for wd in (1, 2, 3, 4)}
    assert WorkingPattern.objects.count() == 1


def test_a_second_run_replaces_what_changed_and_leaves_the_rest():
    hr_sync.sync(Feed({3: GP_WEEK}))
    kept = WorkingPattern.objects.get().pk
    hr_sync.sync(Feed({3: GP_WEEK}))
    assert WorkingPattern.objects.get().pk == kept                       # unchanged: not rewritten
    newer = GP_WEEK + [{"effective_from": "2027-01-04", "days": [{"weekday": 0, "am": "1.00", "pm": "0.00"}]}]
    hr_sync.sync(Feed({3: newer}))
    assert [p.effective_from for p in WorkingPattern.objects.all()] == [date(2026, 4, 1), date(2027, 1, 4)]
    hr_sync.sync(Feed({3: []}))
    assert not WorkingPattern.objects.exists()                           # removed in Practice HR, removed here


def test_a_feed_without_patterns_leaves_the_copies_alone():
    """An older Practice HR sends no `patterns`: nothing is wiped."""
    hr_sync.sync(Feed({3: GP_WEEK}))
    assert hr_sync.sync(Feed()).ok
    assert WorkingPattern.objects.count() == 1


@pytest.mark.parametrize("bad", [
    [{"effective_from": "soon", "days": []}],
    [{"effective_from": "2026-04-01", "days": [{"weekday": 7, "am": "1.00", "pm": "1.00"}]}],
    [{"effective_from": "2026-04-01", "days": [{"weekday": 1, "am": 1, "pm": "1.00"}]}],
    [{"effective_from": "2026-04-01", "days": [{"weekday": 1, "am": "-1.00", "pm": "1.00"}]}],
    [{"effective_from": "2026-04-01"}],
    ["nonsense"],
    "nonsense",
])
def test_an_unreadable_pattern_fails_the_run_naming_the_record_and_never_a_value(bad):
    hr_sync.sync(Feed({3: GP_WEEK}))
    run = hr_sync.sync(Feed({3: bad}))
    assert not run.ok and run.message == "record 3 in the feed: missing or bad patterns"
    assert WorkingPattern.objects.count() == 1                           # the copy stands


def test_the_dry_run_keeps_no_pattern():
    assert hr_sync.preview(Feed({3: GP_WEEK}))["message"] == ""
    assert not WorkingPattern.objects.exists()


def test_two_versions_from_one_date_keep_the_later_sent():
    sent = [{"effective_from": "2026-04-01", "days": [{"weekday": 0, "am": "1.00", "pm": "1.00"}]},
            {"effective_from": "2026-04-01", "days": [{"weekday": 1, "am": "1.00", "pm": "0.00"}]}]
    assert patterns.parse(sent) == [{"effective_from": date(2026, 4, 1), "days": {"1": ["1.00", "0.00"]}}]


def test_the_dialog_flags_a_pattern_day_for_someone_on_hours(client):
    team = make_team("Reception")
    lead = make_person(first_name="Lead", team=team)
    make_team_manager(lead, team)
    client.force_login(make_user_for(lead))
    sam = make_person(first_name="Sam", team=team)
    make_pattern(sam, date(2026, 4, 1), {0: (4, 3.5)})
    make_allowance(sam, date(2027, 1, 1), 138, 48)
    body = client.post("/time-off/add/", {"person": sam.pk, "type": make_type("Holiday").pk, "first_day": MON.isoformat(),
                                          "last_day": MON.isoformat(), "part": "whole", "preview": "1"}).content.decode()
    assert "working pattern — no rota yet" in body and 'placeholder="7 h 30 min"' in body


def test_the_sample_feed_both_apps_test_against_brings_the_gps_pattern():
    """tests/data/people_feed.json is what Practice HR's own tests say it sends."""
    class Sample:
        def people(self):
            return json.loads((Path(__file__).parent / "data" / "people_feed.json").read_text())["people"]
    assert hr_sync.sync(Sample()).ok
    alex = Person.objects.get(hr_employee_id=102)
    shown = costing.pattern_shown(alex, date(2026, 12, 9))
    assert shown == {"from": date(2019, 4, 1), "days": [("Tue", 2 * SESSION), ("Wed", 2 * SESSION), ("Thu", 2 * SESSION)],
                     "total": 6 * SESSION}
    assert WorkingPattern.objects.count() == 1          # nobody else has one
