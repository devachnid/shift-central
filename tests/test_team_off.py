"""Who else is off, shown on the leave request: the clashes for the Waiting
for approval list, and the team's week in the Decide pop-up."""

from datetime import date, time

import pytest

from leave.services import team_off
from shifts.services import options
from tests import clock
from tests.factories import (client_for, make_booking, make_department, make_entry, make_gp_session, make_person, make_team,
                             make_team_manager, make_type, make_user_for)

pytestmark = [pytest.mark.django_db, pytest.mark.today(clock.LATE_2026)]
MON, TUE, WED, THU, FRI = (date(2027, 2, d) for d in range(15, 20))
SAT, SUN = date(2027, 2, 20), date(2027, 2, 21)


def person(name, **kw):
    first, last = name.split()
    return make_person(first_name=first, last_name=last, **kw)


@pytest.fixture
def lead():
    lead = person("Lead Nurse", display_order=900)
    make_user_for(lead)
    make_team_manager(lead, make_team())
    return lead


@pytest.fixture
def priya():
    return person("Priya Shah", display_order=50)


@pytest.fixture
def dan():
    return person("Dan Whitlock", display_order=10)


@pytest.fixture
def ask(priya):
    return make_booking(priya, MON, FRI, status="pending")


def found(b):
    return team_off.clashes([b])[b.pk]


# --- clashes ---------------------------------------------------------------

def test_off_and_asking_are_counted_and_named_with_the_days_that_overlap(ask, dan):
    make_booking(dan, WED, date(2027, 2, 26))
    make_booking(person("Elaine Moss"), THU, status="pending")
    c = found(ask)
    assert c.flag == "1 off, 1 also asking"
    assert c.lines == ["Dan Whitlock off Wed 17 – Fri 19 Feb", "Elaine Moss has asked for Thu 18 Feb"]


def test_nobody_off(ask, dan):
    make_booking(dan, SAT)
    make_booking(dan, date(2027, 2, 14))
    c = found(ask)
    assert (c.flag, c.lines) == ("", [])


def test_the_edges_of_the_dates_count(ask, dan):
    make_booking(dan, date(2027, 2, 8), MON)
    make_booking(person("Elaine Moss"), FRI, date(2027, 2, 26))
    assert found(ask).lines == ["Dan Whitlock off Mon 15 Feb", "Elaine Moss off Fri 19 Feb"]


@pytest.mark.parametrize("status,flag", [("approved", "1 off"), ("cancel_requested", "1 off"), ("pending", "1 also asking"),
                                         ("declined", ""), ("cancelled", "")])
def test_which_statuses_count(ask, dan, status, flag):
    make_booking(dan, TUE, status=status)
    assert found(ask).flag == flag


def test_every_type_counts_and_neither_type_nor_description_is_said(ask, dan):
    make_booking(dan, TUE, type_name="Sick leave", description="Migraine")
    assert found(ask).lines == ["Dan Whitlock off Tue 16 Feb"]


@pytest.mark.parametrize("kw,said", [({"part": "am"}, "(morning)"), ({"part": "pm"}, "(afternoon)"),
                                     ({"part": "times", "start": time(9), "finish": time(11)}, "(09:00–11:00)")])
def test_a_part_day_says_which_part(ask, dan, kw, said):
    make_booking(dan, THU, **kw)
    assert found(ask).lines == [f"Dan Whitlock off Thu 18 Feb {said}"]


def test_two_bookings_are_one_person(ask, dan):
    make_booking(dan, MON)
    make_booking(dan, THU, FRI)
    c = found(ask)
    assert (c.flag, c.lines) == ("1 off", ["Dan Whitlock off Mon 15 Feb, Thu 18 – Fri 19 Feb"])


def test_off_and_asking_too_is_one_person_off(ask, dan):
    make_booking(dan, MON)
    make_booking(dan, THU, status="pending")
    c = found(ask)
    assert (c.flag, c.lines) == ("1 off", ["Dan Whitlock off Mon 15 Feb, has asked for Thu 18 Feb"])


def test_dates_across_a_month_end(priya, dan):
    b = make_booking(priya, date(2027, 2, 22), date(2027, 3, 5), status="pending")
    make_booking(dan, date(2027, 2, 26), date(2027, 3, 1))
    assert found(b).lines == ["Dan Whitlock off Fri 26 Feb – Mon 1 Mar"]


def test_other_teams_hidden_people_and_leavers_are_left_out(ask):
    make_booking(person("Nina Other", team=make_team("Nursing")), TUE)
    make_booking(person("Hattie Hidden", display_on_rota=False), TUE)
    make_booking(person("Leo Left", end_date=date(2027, 2, 14)), TUE)
    assert found(ask).flag == ""


def test_a_person_with_no_team_has_no_answer():
    b = make_booking(person("Tom Alone", team=None), MON, status="pending")
    make_booking(person("Una Alone", team=None), MON)
    assert team_off.clashes([b]) == {}


def test_three_names_then_how_many_more(ask):
    for i, n in enumerate("ABCDE"):
        make_booking(person(f"{n} Person"), TUE)
    c = found(ask)
    assert (c.flag, len(c.lines), len(c.first), c.more) == ("5 off", 5, 3, 2)


# --- the week ---------------------------------------------------------------

def names(w):
    return [r["person"].name for r in w["rows"]]


def cell(w, name, day):
    row = next(r for r in w["rows"] if r["person"].name == name)
    return row["cells"][w["days"].index(day)]


def test_the_week_has_the_person_asking_first_then_rota_order(ask, dan, lead):
    person("Nina Other", team=make_team("Nursing"))
    w = team_off.week(ask, lead.user)
    assert names(w) == ["Priya Shah", "Dan Whitlock", "Lead Nurse"]
    assert w["days"] == [MON, TUE, WED, THU, FRI] and not w["cut"]
    assert [r["asking"] for r in w["rows"]] == [True, False, False]


def test_the_week_is_whole_for_a_one_day_request(priya, lead):
    b = make_booking(priya, THU, status="pending")
    assert team_off.week(b, lead.user)["days"] == [MON, TUE, WED, THU, FRI]


def test_a_cell_has_the_shift_the_session_and_the_leave(ask, dan, lead):
    make_entry(dan, MON, department=make_department("Reception PMC"), wfh=True)
    make_gp_session(dan, TUE, "AM", label="Surgery")
    make_booking(dan, WED, status="pending", part="am")
    w = team_off.week(ask, lead.user)
    assert [t["text"] for t in cell(w, "Dan Whitlock", MON)["work"]] == ["08:00–16:15 Reception PMC WFH"]
    assert [t["text"] for t in cell(w, "Dan Whitlock", TUE)["work"]] == ["AM Surgery"]
    leave = cell(w, "Dan Whitlock", WED)["leave"]
    assert (leave["text"], leave["pending"]) == ("Holiday (morning), requested", True)


def test_the_weekend_shows_only_when_it_matters(ask, dan, lead):
    make_entry(dan, SAT)
    assert team_off.week(ask, lead.user)["days"] == [MON, TUE, WED, THU, FRI, SAT]


def test_a_request_over_the_weekend_shows_it(priya, lead):
    b = make_booking(priya, FRI, date(2027, 2, 22), status="pending")
    assert team_off.week(b, lead.user)["days"][4:8] == [FRI, SAT, SUN, date(2027, 2, 22)]


def test_only_two_weeks_are_drawn(priya, dan, lead):
    b = make_booking(priya, WED, date(2027, 3, 5), status="pending")
    make_booking(dan, date(2027, 3, 4))
    w = team_off.week(b, lead.user)
    assert w["cut"] and w["days"][0] == MON and w["days"][-1] <= date(2027, 2, 28)
    assert found(b).lines == ["Dan Whitlock off Thu 4 Mar"], "the names cover the whole request"


def test_a_person_hidden_from_the_rota_still_has_their_own_row(lead):
    b = make_booking(person("Hattie Hidden", display_on_rota=False), MON, status="pending")
    assert names(team_off.week(b, lead.user))[0] == "Hattie Hidden"


def test_the_viewers_rota_options_do_not_hide_teammates(ask, dan, lead):
    options.save(lead.user, {"only_my_shifts": True, "hide_no_shifts": True})
    assert "Dan Whitlock" in names(team_off.week(ask, lead.user))


def test_no_team_no_week(lead):
    assert team_off.week(make_booking(person("Tom Alone", team=None), MON, status="pending"), lead.user) is None


def test_the_rota_link(priya):
    b = make_booking(priya, WED, date(2027, 3, 2), status="pending")
    assert team_off.rota_url(b) == f"/rota/?from=2027-02-15&weeks=3&team={priya.team_id}"
    long = make_booking(priya, date(2027, 4, 5), date(2027, 12, 31), status="pending")
    assert "weeks=20" in team_off.rota_url(long)


# --- the page and the pop-up ------------------------------------------------

def test_the_list_has_an_also_off_column(ask, dan, lead):
    make_booking(dan, TUE)
    make_booking(person("Elaine Moss"), date(2027, 3, 5), status="pending")
    make_booking(person("Cass Cancel"), date(2027, 6, 1), status="cancel_requested")
    body = client_for(lead).get("/time-off/approve/").content.decode()
    assert "<th>Also off</th>" in body
    assert "1 off</span>" in body and "Dan Whitlock off Tue 16 Feb" in body
    assert body.count("Nobody else off") == 1, "Elaine's; a cancellation request says neither"


def test_the_list_says_there_is_no_team_to_check():
    boss = person("Boss Person")
    make_booking(person("Tom Alone", team=None), MON, status="pending")
    assert "No team to check" in client_for(boss, is_all_teams_manager=True).get("/time-off/approve/").content.decode()


def test_the_pop_up_shows_the_names_and_week_above_the_costs(ask, dan, lead):
    make_booking(dan, TUE)
    body = client_for(lead).get(f"/time-off/{ask.pk}/decide/").content.decode()
    order = [body.index(s) for s in ("1 off</span>", "Dan Whitlock off Tue 16 Feb", 'class="team-week"', "Open on the rota",
                                     "Allowance used", 'value="approve"')]
    assert order == sorted(order)
    assert f"/rota/?from=2027-02-15&amp;weeks=1&amp;team={ask.person.team_id}" in body


def test_a_cancellation_request_has_the_week_and_no_flag(priya, dan, lead):
    b = make_booking(priya, MON, status="cancel_requested")
    make_booking(dan, MON)
    body = client_for(lead).get(f"/time-off/{b.pk}/decide/").content.decode()
    assert 'class="team-week"' in body and "off-flag" not in body


def test_another_teams_manager_cannot_open_it(ask):
    other = person("Olga Other", team=make_team("Nursing"))
    make_user_for(other)
    make_team_manager(other, other.team)
    assert client_for(other).get(f"/time-off/{ask.pk}/decide/").status_code == 403


def test_the_clashes_cost_the_same_queries_however_many_requests(django_assert_max_num_queries):
    rows = [make_booking(person(f"P{i} Person", team=make_team(f"Team {i % 3}")), MON, FRI, status="pending", type=make_type())
            for i in range(12)]
    with django_assert_max_num_queries(1):
        assert len(team_off.clashes(rows)) == 12
