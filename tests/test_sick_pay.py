"""Occupational sick pay: the scheme on a Practice HR contract (months on
full pay, then on half pay, by service), turned into working time on the
person's working week and counted over a rolling 12 months."""

from datetime import date, timedelta
from decimal import Decimal as D

import pytest

from leave.models import BookingDay
from leave.services import sick_pay
from tests.factories import make_contract, make_pattern, make_person, make_sick

pytestmark = [pytest.mark.django_db, pytest.mark.today(date(2026, 6, 30))]
DAY = 27000          # 7 h 30 min
MONTH = 585000       # 37.5 h a week x 52 / 12 = 162 h 30 min


def _person(scheme=(("0", "1", "1"),), weekly="37.5", **kw):
    p = make_person(weekly_hours=D(weekly), days_per_week=kw.pop("days", 5), **kw)
    c = make_contract(p, weekly=weekly)
    c.sick_pay = [[int(a), f"{D(f):.2f}", f"{D(h):.2f}"] for a, f, h in scheme]
    c.save()
    return p


def _sick(person, first, weekdays, seconds=DAY):
    """A costed sickness entry of `weekdays` working days, Monday to Friday."""
    days, day = [], first
    while len(days) < weekdays:
        if day.weekday() < 5:
            days.append(day)
        day += timedelta(days=1)
    b = make_sick(person, days[0], days[-1])
    BookingDay.objects.bulk_create([BookingDay(booking=b, day=d, cost_seconds=seconds, source="rota") for d in days])
    return b


def test_a_month_is_a_twelfth_of_a_year_of_the_working_week():
    p = _person()
    assert sick_pay.allowance(p, date(2026, 6, 30)) == (MONTH, MONTH)
    assert sick_pay.day_seconds(p, date(2026, 6, 30)) == DAY


def test_nobody_without_a_scheme_is_tracked():
    p = make_person(weekly_hours=D("37.5"), days_per_week=5)
    make_contract(p)
    b = _sick(p, date(2026, 1, 5), 3)
    assert not sick_pay.tracked(p)
    assert sick_pay.shares(p) is None and sick_pay.position(p) is None and sick_pay.for_booking(b) is None


def test_full_pay_runs_out_part_way_through_a_day_then_half_pay():
    p = _person()
    b = _sick(p, date(2026, 1, 5), 30)                      # 225 h; the scheme gives 162 h 30 min of each
    got = sick_pay.for_booking(b)
    assert got["total"] == 30 * DAY
    assert got["full"] == {"seconds": MONTH, "days": "21.7", "from": date(2026, 1, 5)}
    assert got["half"] == {"seconds": 30 * DAY - MONTH, "days": "8.3", "from": date(2026, 2, 3)}     # day 22 is split 5 h and 2 h 30 min
    assert got["none"] == {"seconds": 0, "days": "0", "from": None}
    day_22 = next(s for s in sick_pay.shares(p) if s.day == date(2026, 2, 3))
    assert (day_22.full, day_22.half, day_22.none) == (5 * 3600, 9000, 0)


def test_after_full_and_half_pay_neither_is_left():
    p = _person()
    b = _sick(p, date(2026, 1, 5), 50)
    got = sick_pay.for_booking(b)
    assert (got["full"]["seconds"], got["half"]["seconds"], got["none"]["seconds"]) == (MONTH, MONTH, 50 * DAY - 2 * MONTH)
    assert got["none"]["from"] == date(2026, 3, 5)           # day 44: 43 days and 2 h 30 min are covered
    left = sick_pay.position(p)
    assert left["full"]["left"] == 0 and left["half"]["left"] == 0 and left["full"]["left_days"] == "0"
    assert left["none_used"] == 50 * DAY - 2 * MONTH


def test_a_later_entry_starts_where_the_earlier_ones_left_off():
    p = _person()
    _sick(p, date(2026, 1, 5), 20)
    second = sick_pay.for_booking(_sick(p, date(2026, 4, 6), 5))
    assert second["full"]["seconds"] == MONTH - 20 * DAY and second["half"]["seconds"] == 25 * DAY - MONTH
    assert second["half"]["from"] == date(2026, 4, 7)


def test_sickness_more_than_twelve_months_back_no_longer_counts():
    p = _person()
    _sick(p, date(2025, 6, 2), 20)                           # 2 to 27 June 2025
    left = sick_pay.position(p, date(2026, 6, 15))           # the 12 months from 16 June 2025: 10 of those days
    assert left["from"] == date(2025, 6, 16) and left["full"]["used"] == 10 * DAY
    assert left["full"]["left_days"] == "11.7" and left["half"]["left_days"] == "21.7"
    assert sick_pay.position(p, date(2026, 6, 27))["full"]["used"] == 0
    later = sick_pay.for_booking(_sick(p, date(2026, 6, 22), 5))      # by then only 22 to 27 June 2025 is in the window
    assert later["full"]["seconds"] == 5 * DAY


def test_the_step_reached_by_service_applies_from_its_anniversary():
    p = _person(scheme=(("0", "1", "1"), ("2", "3", "2")), start_date=date(2024, 3, 2))
    assert sick_pay.months(p, date(2026, 3, 1)) == (D("1"), D("1"))
    assert sick_pay.months(p, date(2026, 3, 2)) == (D("3"), D("2"))
    assert sick_pay.allowance(p, date(2026, 3, 2)) == (3 * MONTH, 2 * MONTH)
    b = _sick(p, date(2026, 1, 26), 40)                      # 25 days before the anniversary, 15 from it
    got = sick_pay.for_booking(b)
    # Before 2 March: a month on full pay, the rest on half. From 2 March three months are on full pay, so full pay resumes.
    assert got["full"]["seconds"] == MONTH + 15 * DAY and got["half"]["seconds"] == 25 * DAY - MONTH and got["none"]["seconds"] == 0


def test_a_scheme_whose_first_step_is_not_reached_gives_nothing_yet():
    p = _person(scheme=(("1", "2", "2"),), start_date=date(2026, 1, 5))
    assert sick_pay.months(p, date(2026, 6, 1)) == (D(0), D(0))
    assert sick_pay.for_booking(_sick(p, date(2026, 6, 1), 2))["none"]["seconds"] == 2 * DAY


def test_the_working_pattern_sets_the_week_and_the_day():
    p = _person(weekly="24", days=4)
    make_pattern(p, date(2024, 1, 8), {0: (4, 4), 1: (4, 4), 2: (4, 4)})       # three 8 hour days
    assert sick_pay.week(p, date(2026, 6, 1)) == (24 * 3600, 3)
    assert sick_pay.allowance(p, date(2026, 6, 1))[0] == 104 * 3600            # 13 of their days
    assert sick_pay.position(p)["full"]["most_days"] == "13"


def test_a_gp_is_counted_in_sessions_two_to_a_day():
    p = make_person(is_gp=True)
    c = make_contract(p, weekly="6", unit="sessions", base="6")
    c.sick_pay = [[0, "1.00", "1.00"]]
    c.save()
    assert sick_pay.week(p, date(2026, 6, 1)) == (90000, D("3"))
    assert sick_pay.day_seconds(p, date(2026, 6, 1)) == 30000                  # 8 h 20 min
    assert sick_pay.position(p)["full"]["most_days"] == "13"


def test_a_dates_only_entry_counts_the_pattern_or_a_seventh_of_the_week():
    p = _person()
    make_sick(p, date(2026, 1, 5), date(2026, 1, 11), dates_only=True)          # no pattern: a week off is a week's hours
    assert sum(s.seconds for s in sick_pay.shares(p)) == 7 * (37.5 * 3600 // 7)
    q = _person(first_name="Pat")
    make_pattern(q, date(2024, 1, 8), {wd: (3.75, 3.75) for wd in range(5)})
    make_sick(q, date(2026, 1, 5), date(2026, 1, 11), dates_only=True)
    assert [s.seconds for s in sick_pay.shares(q)] == [DAY] * 5


def test_an_entry_not_saved_yet_can_be_shown():
    p = _person()
    _sick(p, date(2026, 1, 5), 20)
    taken = sick_pay.shares(p, extra=[(date(2026, 4, 6), DAY), (date(2026, 4, 7), DAY)])
    got = sick_pay.split(taken, None, DAY)
    assert got["full"]["seconds"] == MONTH - 20 * DAY and got["half"]["seconds"] == 2 * DAY - (MONTH - 20 * DAY)


def test_cancelled_sickness_and_other_leave_do_not_count():
    from tests.factories import make_booking
    p = _person()
    b = _sick(p, date(2026, 1, 5), 3)
    b.status = "cancelled"
    b.save()
    h = make_booking(p, date(2026, 2, 2))
    BookingDay.objects.create(booking=h, day=date(2026, 2, 2), cost_seconds=DAY)
    assert sick_pay.shares(p) == []


# The screens.

def _manager():
    from tests.factories import client_for, make_team
    boss = make_person(first_name="Boss", team=make_team("Management"))
    return client_for(boss, is_all_teams_manager=True)


def test_my_leave_shows_what_is_left_in_days():
    from tests.factories import client_for
    p = _person()
    _sick(p, date(2026, 1, 5), 4)
    body = client_for(p).get("/time-off/mine/").content.decode()
    assert "Sick pay" in body and "17.7 days" in body and "of 21.7 (1 month)" in body and "4 used" in body
    assert "21.7 days" in body                               # half pay untouched
    assert "1 Jul 2025" in body                              # the 12 months to today, 30 June 2026


def test_my_leave_says_nothing_without_a_scheme():
    from tests.factories import client_for
    p = make_person(weekly_hours=D("37.5"), days_per_week=5)
    assert "Sick pay" not in client_for(p).get("/time-off/mine/").content.decode()


def test_the_entry_shows_how_it_is_paid_to_the_person_and_their_manager_only():
    from tests.factories import client_for
    p = _person()
    b = _sick(p, date(2026, 1, 5), 30)
    for client in (client_for(p), _manager()):
        body = client.get(f"/time-off/{b.pk}/").content.decode()
        assert "full pay 21.7 days" in body and "half pay 8.3 days from Tue 3 Feb 2026" in body and "statutory sick pay only" not in body
    other = make_person(first_name="Olly", team=p.team)
    r = client_for(other).get(f"/time-off/{b.pk}/")
    assert r.status_code == 404 or "Sick pay" not in r.content.decode()


def test_the_staff_profile_shows_the_same_to_a_manager():
    p = _person()
    _sick(p, date(2026, 1, 5), 50)
    body = _manager().get(f"/staff/{p.pk}/profile/?tab=hours").content.decode()
    assert "Full pay left" in body and "After full and half pay" in body and "statutory sick pay only" in body


def test_the_time_off_dialog_shows_the_pay_before_the_entry_is_saved_and_the_same_after():
    from leave.models import Booking
    from tests.factories import make_type
    p = _person()
    _sick(p, date(2026, 1, 5), 20)                          # 20 of the 21.7 days of full pay
    sick = make_type("Sick leave", requestable=False, sickness=True)
    data = {"person": p.pk, "type": sick.pk, "first_day": "2026-06-22", "last_day": "2026-06-26", "part": "whole", "manager_note": ""}
    c = _manager()
    body = c.post("/time-off/add/", {**data, "preview": "1"}).content.decode()
    assert "Sick pay:" in body and "full pay 1.7 days" in body and "half pay 3.3 days from Tue 23 Jun 2026" in body
    assert c.post("/time-off/add/", data).json() == {"refresh": True}
    saved = sick_pay.for_booking(Booking.objects.get(first_day=date(2026, 6, 22)))
    assert (saved["full"]["days"], saved["half"]["days"], saved["half"]["from"]) == ("1.7", "3.3", date(2026, 6, 23))
    edit = c.post(f"/time-off/{Booking.objects.get(first_day=date(2026, 6, 22)).pk}/edit/", {**data, "preview": "1"}).content.decode()
    assert "full pay 1.7 days" in edit                      # the entry being edited is not counted twice


def test_two_entries_on_one_day_share_what_is_left():
    p = _person()
    _sick(p, date(2026, 1, 5), 21)                           # leaves 5 h of full pay
    day = date(2026, 3, 2)
    for _ in range(2):
        b = make_sick(p, day)
        BookingDay.objects.create(booking=b, day=day, cost_seconds=4 * 3600, source="half")
    last = [s for s in sick_pay.shares(p) if s.day == day]
    assert [(s.full, s.half) for s in last] == [(4 * 3600, 0), (3600, 3 * 3600)]


# Service, the payroll report and the sickness summary.

def test_service_counts_from_the_continuous_service_date():
    p = _person(scheme=(("0", "1", "1"), ("5", "6", "6")), start_date=date(2024, 1, 8))
    assert sick_pay.months(p, date(2026, 6, 30)) == (D("1"), D("1"))
    p.service_date = date(2020, 9, 1)                        # earlier service the contract recognises
    p.save()
    assert sick_pay.months(p, date(2026, 6, 30)) == (D("6"), D("6"))
    assert sick_pay.months(p, date(2025, 8, 31)) == (D("1"), D("1")) and sick_pay.months(p, date(2025, 9, 1)) == (D("6"), D("6"))


def test_the_payroll_report_splits_the_months_sickness_by_pay():
    from payroll.services import report, xlsx
    from people.models import Person
    p = _person()
    _sick(p, date(2026, 1, 5), 30)                           # to 13 Feb: full pay runs out on 3 Feb
    q = make_person(first_name="Quin", weekly_hours=D("37.5"), days_per_week=5)
    make_contract(q)
    _sick(q, date(2026, 2, 2), 2)                            # no scheme
    rows = {r.person.pk: r for r in report.rows(Person.objects.all(), date(2026, 2, 1))}
    feb = rows[p.pk]
    assert feb.sickness == 10 * DAY and feb.sick_pay_tracked
    assert (feb.sick_full, feb.sick_half, feb.sick_ssp) == (MONTH - 20 * DAY, 10 * DAY - (MONTH - 20 * DAY), 0)
    assert feb.sick_full + feb.sick_half + feb.sick_ssp == feb.sickness
    assert not rows[q.pk].sick_pay_tracked and rows[q.pk].sick_full == 0
    assert xlsx._row(feb, [])[11:14] != [None, None, None] and xlsx._row(rows[q.pk], [])[11:14] == [None, None, None]
    body = _manager().get("/reports/payroll/?month=2026-02").content.decode()
    assert "full pay 12 h 30 min" in body and "half pay 62 h 30 min" in body


def test_a_month_sent_before_sick_pay_was_reported_shows_no_correction_for_it():
    from payroll.services import report
    p = _person()
    _sick(p, date(2026, 1, 5), 30)
    now = {str(r.person.pk): r for r in report.rows([p], date(2026, 2, 1))}
    sent = {pk: {k: v for k, v in r.figures().items() if k not in report.SICK_PAY_FIELDS} for pk, r in now.items()}
    assert report.differences(date(2026, 2, 1), sent, now) == []
    sent[str(p.pk)]["sick_half"] = 0                         # reported, and since changed
    assert [c.field for c in report.differences(date(2026, 2, 1), sent, now)] == ["sick_half"]


def test_the_sickness_summary_shows_what_is_left_and_how_each_entry_is_paid():
    from absence.services import onepager
    from tests.factories import make_user_for
    p = _person()
    _sick(p, date(2026, 1, 5), 30)
    boss = make_person(first_name="Boss")
    user = make_user_for(boss, is_all_teams_manager=True)
    data = onepager.summary(user, date(2026, 1, 1), date(2026, 6, 30), person=p)
    row = data["people"][0]
    assert (row.full_left, row.half_left) == ("0 of 21.7", "13.3 of 21.7")
    assert data["episodes"][0].pay_text == "full pay 21.7 days · half pay 8.3 days from 3 Feb 2026"
    people, entries = onepager.sections(data)[2], onepager.sections(data)[3]
    assert people[1][-2:] == ["Full pay left (days)", "Half pay left (days)"] and people[2][0][-2:] == ["0 of 21.7", "13.3 of 21.7"]
    assert entries[1][-1] == "Sick pay" and entries[2][0][-1].startswith("full pay 21.7 days")
    nobody = onepager.summary(user, date(2026, 1, 1), date(2026, 6, 30), person=boss)["people"][0]
    assert (nobody.full_left, nobody.half_left) == ("", "")
