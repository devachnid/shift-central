"""Allowance spec 2026-11-18, section 7: refresh keeps the Allowance rows in
step with the contracts after each read of Practice HR. The table in 7.2 is
tested row by row."""

import json
import logging
from datetime import date
from decimal import Decimal as D
from pathlib import Path

import pytest
from django.utils import timezone

from leave.models import BankHoliday
from leave.services import entitlement
from leave.services import settings as leave_settings
from people.models import Allowance, AuditEntry, Person
from people.services import hr_sync, profiles
from tests.factories import make_allowance, make_bank_holiday, make_contract, make_person

pytestmark = [pytest.mark.django_db, pytest.mark.today(date(2026, 11, 2))]
Y26, Y27, Y28 = date(2026, 1, 1), date(2027, 1, 1), date(2028, 1, 1)
JUNE = date(2027, 6, 1)
RECEPTION = [(1, 23)]
SAMPLE = Path(__file__).parent / "data" / "people_feed.json"


def _sam(weekly="37.5", **kw):
    """Full time since June 2025: 23 days in 2027, so 172 h 30 min and 60 h."""
    sam = make_person(start_date=date(2025, 6, 1), weekly_hours=D(weekly), days_per_week=5, **kw)
    make_contract(sam, weekly, steps=RECEPTION)
    return sam


def _rows(person, year=Y27):
    return list(Allowance.objects.filter(person=person, leave_year=year).order_by("from_day"))


def _figures(person, year=Y27):
    return [(r.from_day, r.annual_hours, r.bank_holiday_hours, r.source, r.checked_at is not None) for r in _rows(person, year)]


def _audit(row):
    return {a.field: (a.before, a.after) for a in AuditEntry.objects.filter(model="people.allowance", object_id=row.pk)}


def _check(row, user):
    """As a manager's Confirm leaves a row."""
    profiles.write_allowance(user, row, {"checked_at": timezone.now(), "checked_by": user}, note="allowance checked")


# --- 7.2, row by row ---------------------------------------------------------------------------

def test_no_row_creates_one_worked_out_and_waiting():
    sam = _sam()
    result = entitlement.refresh()
    assert (result.written, result.failed) == (1, 0)
    assert _figures(sam) == [(Y27, D("172.5"), D("60"), "worked_out", False)]
    (row,) = _rows(sam)
    assert row.needs_checking and row.checked_by is None and row.weekly_hours is None
    assert _audit(row) == {"annual_hours": ("", "172.50"), "bank_holiday_hours": ("", "60.00"), "source": ("", "worked_out")}
    entry = AuditEntry.objects.filter(model="people.allowance", object_id=row.pk).first()
    assert entry.actor is None and entry.actor_email == "practice-hr"
    assert entry.note == ("from Practice HR: 23 days (1 complete year on 1 Jan 2027) × 37.5 h ÷ 5 = 172 h 30 min; "
                          "8 bank holidays × 37.5 h ÷ 5 = 60 h")
    assert not Allowance.objects.filter(leave_year=Y26).exists()          # 2026 ended before launch: never worked out


def test_a_worked_out_row_with_the_same_figures_is_left_alone(all_teams_user):
    sam = _sam()
    entitlement.refresh()
    _check(_rows(sam)[0], all_teams_user)
    audited = AuditEntry.objects.count()
    assert entitlement.refresh().written == 0
    (row,) = _rows(sam)
    assert row.checked_by == all_teams_user and AuditEntry.objects.count() == audited


def test_a_worked_out_row_with_different_figures_is_rewritten_and_waits_again(all_teams_user):
    sam = _sam()
    entitlement.refresh()
    _check(_rows(sam)[0], all_teams_user)
    make_bank_holiday(date(2027, 6, 14), "An extra bank holiday")           # nine in the year now
    AuditEntry.objects.all().delete()
    assert entitlement.refresh().written == 1
    (row,) = _rows(sam)
    assert (row.bank_holiday_hours, row.source, row.checked_at, row.checked_by) == (D("67.5"), "worked_out", None, None)
    assert _audit(row) == {"bank_holiday_hours": ("60.00", "67.50"), "checked": (f"by {all_teams_user.email}", "")}


def test_a_copied_row_with_different_figures_becomes_worked_out():
    sam = _sam()
    make_allowance(sam, Y27, 150, 60, source="copied")
    entitlement.refresh()
    assert _figures(sam) == [(Y27, D("172.5"), D("60"), "worked_out", False)]


def test_a_copied_row_with_the_same_figures_becomes_worked_out_and_its_check_is_left_as_it_is(all_teams_user):
    waiting = _sam(first_name="Waiting")
    row = make_allowance(waiting, Y27, D("172.5"), 60, source="copied")
    checked = _sam(first_name="Checked")
    _check(make_allowance(checked, Y27, D("172.5"), 60, source="copied"), all_teams_user)
    AuditEntry.objects.all().delete()
    assert entitlement.refresh().written == 2
    assert _figures(waiting) == [(Y27, D("172.5"), D("60"), "worked_out", False)]         # still "not yet checked"
    assert _audit(row) == {"source": ("copied", "worked_out")}
    (kept,) = _rows(checked)
    assert (kept.source, kept.checked_by) == ("worked_out", all_teams_user) and not kept.needs_checking
    assert entitlement.refresh().written == 0


def test_a_typed_row_with_the_same_figures_follows_the_contract_from_now_on():
    sam = _sam()
    make_allowance(sam, Y27, D("172.50"), D("60.00"))
    assert entitlement.refresh().written == 1
    (row,) = _rows(sam)
    assert (row.source, row.checked_by) == ("worked_out", None) and row.checked_at is not None and not row.needs_checking
    assert _audit(row) == {"source": ("typed", "worked_out"), "checked": ("", "automatically")}


def test_a_typed_row_with_different_figures_is_never_changed():
    sam = _sam()
    make_allowance(sam, Y27, 180, 60)
    assert entitlement.refresh().written == 0
    assert _figures(sam) == [(Y27, D("180"), D("60"), "typed", False)]
    assert not AuditEntry.objects.filter(model="people.allowance").exists()


# --- 7.3: changes during the year ---------------------------------------------------------------

def _part_time_then_30_from_june():
    sam = make_person(start_date=date(2025, 6, 1), weekly_hours=D("22.5"), days_per_week=3)
    old = make_contract(sam, "22.5", steps=RECEPTION, to_day=date(2027, 5, 31))
    new = make_contract(sam, "30", steps=RECEPTION, from_day=JUNE)
    return sam, old, new


def test_a_mid_year_contract_adds_a_dated_row_with_the_hours_and_the_days_then_in_force():
    sam, _, _ = _part_time_then_30_from_june()
    assert entitlement.refresh().written == 2
    assert _figures(sam) == [(Y27, D("103.5"), D("36"), "worked_out", False), (JUNE, D("138"), D("48"), "worked_out", False)]
    dated = _rows(sam)[1]
    assert (dated.weekly_hours, dated.days_per_week, dated.hours_applied) == (D("30"), 3, True)
    assert _audit(dated) == {"annual_hours": ("", "138.00"), "bank_holiday_hours": ("", "48.00"), "weekly_hours": ("", "30.00"),
                             "days_per_week": ("", "3"), "source": ("", "worked_out"), "from_day": ("", "2027-06-01")}


def test_the_days_then_in_force_come_from_the_row_before_when_it_carries_them():
    sam, _, new = _part_time_then_30_from_june()
    new.to_day = date(2027, 8, 31)
    new.save()
    make_contract(sam, "37.5", steps=RECEPTION, from_day=date(2027, 9, 1))
    entitlement.refresh()
    june = _rows(sam)[1]
    june.days_per_week = 4
    june.save()
    Allowance.objects.filter(person=sam, from_day=date(2027, 9, 1)).delete()
    entitlement.refresh()
    assert [r.days_per_week for r in _rows(sam)] == [None, 4, 4]


def test_a_typed_dated_row_on_the_same_day_is_kept_and_a_typed_one_that_matches_is_adopted():
    sam, _, _ = _part_time_then_30_from_june()
    make_allowance(sam, Y27, D("103.5"), 36)
    make_allowance(sam, Y27, 140, 48, from_day=JUNE, weekly_hours=D("30"), days_per_week=4)
    entitlement.refresh()
    assert _figures(sam) == [(Y27, D("103.5"), D("36"), "worked_out", True), (JUNE, D("140"), D("48"), "typed", False)]


def test_a_corrected_contract_date_moves_the_dated_row(all_teams_user):
    sam, old, new = _part_time_then_30_from_june()
    entitlement.refresh()
    old.to_day, new.from_day = date(2027, 6, 30), date(2027, 7, 1)        # Practice HR corrects the date
    old.save()
    new.save()
    AuditEntry.objects.all().delete()
    assert entitlement.refresh().written == 2
    assert [r.from_day for r in _rows(sam)] == [Y27, date(2027, 7, 1)]
    gone = AuditEntry.objects.get(model="people.person", object_id=sam.pk)
    assert (gone.field, gone.before, gone.after) == ("allowance from 1 Jun 2027", "138.00 h and 48.00 h", "")
    assert gone.note == "from Practice HR: the contracts no longer change on this day"


def test_a_typed_dated_row_is_never_deleted():
    sam = _sam()
    make_allowance(sam, Y27, D("172.5"), 60)
    make_allowance(sam, Y27, 138, 48, from_day=JUNE, weekly_hours=D("30"), days_per_week=4)
    entitlement.refresh()
    assert [(r.from_day, r.source) for r in _rows(sam)] == [(Y27, "worked_out"), (JUNE, "typed")]


def test_a_change_to_the_terms_alters_every_period_and_they_wait_again(all_teams_user):
    sam, old, new = _part_time_then_30_from_june()
    entitlement.refresh()
    for row in _rows(sam):
        _check(row, all_teams_user)
    for contract in (old, new):
        contract.leave_base, contract.leave_steps = D("25"), []
        contract.save()
    assert entitlement.refresh().written == 2
    assert _figures(sam) == [(Y27, D("112.5"), D("36"), "worked_out", False), (JUNE, D("150"), D("48"), "worked_out", False)]


# --- 7.6: the setting ----------------------------------------------------------------------------

def test_with_the_setting_off_rows_are_written_already_checked_and_waiting_ones_are_left():
    waiting = _sam(first_name="Waiting")
    entitlement.refresh()
    setting = leave_settings.get()
    setting.allowances_need_checking = False
    setting.save()
    new = _sam(first_name="New")
    make_bank_holiday(date(2027, 6, 14), "An extra bank holiday")           # changes Waiting's row as well
    entitlement.refresh()
    (row,) = _rows(new)
    assert row.checked_at is not None and row.checked_by is None and not row.needs_checking
    assert _audit(row)["checked"] == ("", "automatically")
    (changed,) = _rows(waiting)
    assert changed.bank_holiday_hours == D("67.5") and not changed.needs_checking

    untouched = _sam(first_name="Untouched")
    make_allowance(untouched, Y27, D("172.5"), D("67.5"), source="worked_out")     # waiting since before, and still right
    entitlement.refresh()
    assert _rows(untouched)[0].needs_checking


# --- 7.1 and 7.4: which years ---------------------------------------------------------------------

def test_before_1_january_only_next_year_is_worked_out_and_from_1_january_both(today):
    sam = _sam()
    entitlement.refresh()
    assert not _rows(sam, Y26) and len(_rows(sam, Y27)) == 1 and not _rows(sam, Y28)
    for day in BankHoliday.objects.filter(day__year=2027):
        make_bank_holiday(day.day.replace(year=2028), day.name)
    today(date(2027, 1, 1))
    entitlement.refresh()
    assert _figures(sam, Y27) == [(Y27, D("172.5"), D("60"), "worked_out", False)]
    assert _figures(sam, Y28) == [(Y28, D("172.5"), D("60"), "worked_out", False)]      # next year's exists from the first day of this one


def test_a_step_is_reached_for_the_next_leave_year(today):
    sam = make_person(start_date=date(2026, 6, 1), weekly_hours=D("37.5"), days_per_week=5)
    make_contract(sam, "37.5", steps=RECEPTION)
    today(date(2027, 1, 1))
    entitlement.refresh()
    assert _rows(sam, Y27)[0].annual_hours == D("165") and _rows(sam, Y28)[0].annual_hours == D("172.5")


def test_a_finished_year_is_never_written(today):
    sam, old, new = _part_time_then_30_from_june()
    today(date(2027, 3, 1))
    entitlement.refresh()
    before = _figures(sam, Y27)
    today(date(2028, 1, 1))
    old.to_day, new.from_day = date(2027, 6, 30), date(2027, 7, 1)        # a change dated inside the year that has ended
    old.save()
    new.save()
    entitlement.refresh()
    assert _figures(sam, Y27) == before


def test_a_year_the_person_is_not_employed_in_gets_nothing():
    sam = _sam(end_date=date(2026, 12, 31))
    assert entitlement.refresh().written == 0 and not Allowance.objects.filter(person=sam).exists()


def test_someone_who_has_left_is_not_refreshed():
    sam = _sam(end_date=date(2026, 10, 14))
    assert entitlement.refresh().written == 0 and not Allowance.objects.filter(person=sam).exists()


def test_a_starter_is_worked_out_before_day_one():
    sam = make_person(start_date=date(2027, 3, 1))
    make_contract(sam, "30", steps=RECEPTION)
    entitlement.refresh()
    assert _figures(sam) == [(Y27, D("132"), D("48"), "worked_out", False)]


# --- 7.5: a year that is not worked out -----------------------------------------------------------

def _trainee():
    doc = make_person(first_name="Riley", is_gp=True, start_date=date(2026, 8, 5))
    make_contract(doc, 8, None, unit="sessions", type_name="GP trainee")
    return doc


def test_next_year_is_copied_from_this_years_last_row_and_waits(today):
    doc = _trainee()
    assert entitlement.refresh().written == 0                             # nothing typed yet: nothing to copy
    today(date(2027, 2, 1))
    make_allowance(doc, Y27, 250, D("66.6667"))
    make_allowance(doc, Y27, 200, 50, from_day=date(2027, 8, 4))
    assert entitlement.refresh().written == 1
    assert _figures(doc, Y28) == [(Y28, D("200"), D("50"), "copied", False)]
    (row,) = _rows(doc, Y28)
    assert row.needs_checking
    assert AuditEntry.objects.filter(model="people.allowance", object_id=row.pk).first().note == "from Practice HR: copied from 2027"
    assert entitlement.refresh().written == 0                             # once only
    assert _figures(doc, Y27) == [(Y27, D("250"), D("66.6667"), "typed", False), (date(2027, 8, 4), D("200"), D("50"), "typed", False)]


def test_nothing_is_copied_until_practice_hr_has_sent_someone_a_contract(today):
    today(date(2027, 2, 1))
    plain = make_person(first_name="Plain")
    make_allowance(plain, Y27, 138, 48)
    assert entitlement.refresh().written == 0 and not _rows(plain, Y28)          # exactly as before this release


def test_nothing_is_copied_over_a_year_that_has_rows_or_for_a_leaver(today):
    today(date(2027, 2, 1))
    doc = _trainee()
    make_allowance(doc, Y27, 250, 60)
    make_allowance(doc, Y28, 260, 60)
    plain = make_person(first_name="Plain")                               # no contract in Practice HR yet: copied too (7.5)
    make_allowance(plain, Y27, 138, 48)
    leaver = make_person(first_name="Leaver", end_date=date(2027, 6, 30))
    make_allowance(leaver, Y27, 138, 48)
    entitlement.refresh()
    assert _figures(doc, Y28) == [(Y28, D("260"), D("60"), "typed", False)]
    assert _figures(plain, Y28) == [(Y28, D("138"), D("48"), "copied", False)]
    assert not _rows(leaver, Y28)


def test_bank_staff_are_typed_and_copied_forward_like_anyone_whose_year_is_not_worked_out(today):
    today(date(2027, 2, 1))
    bank = make_person(first_name="Bank", start_date=date(2025, 6, 1))
    make_contract(bank, 0, steps=RECEPTION)                               # a weekly amount of 0
    make_allowance(bank, Y27, 40, 0)
    assert entitlement.refresh().written == 1
    assert _figures(bank, Y27) == [(Y27, D("40"), D("0"), "typed", False)]
    assert _figures(bank, Y28) == [(Y28, D("40"), D("0"), "copied", False)]


def test_a_worked_out_year_is_copied_into_a_next_year_with_no_contract(today):
    today(date(2027, 2, 1))
    sam = make_person(start_date=date(2025, 6, 1))
    make_contract(sam, "37.5", steps=RECEPTION, to_day=date(2027, 12, 31))           # nothing after it
    entitlement.refresh()
    assert _figures(sam, Y28) == [(Y28, D("172.5"), D("60"), "copied", False)]


# --- failures, and the sync -----------------------------------------------------------------------

def test_one_persons_failure_is_logged_by_id_and_the_rest_are_done(monkeypatch, caplog):
    bad, good = _sam(first_name="Bad"), _sam(first_name="Good")
    real = entitlement._refresh_person

    def flaky(person, *args):
        if person.pk == bad.pk:
            Allowance.objects.create(person=person, leave_year=Y27, annual_hours=1, bank_holiday_hours=1)
            raise RuntimeError("boom")
        return real(person, *args)
    monkeypatch.setattr(entitlement, "_refresh_person", flaky)
    with caplog.at_level(logging.INFO, logger="leave.entitlement"):
        result = entitlement.refresh()
    assert (result.written, result.failed) == (1, 1)
    assert not _rows(bad) and len(_rows(good)) == 1                       # the failed person's half-written row is rolled back
    assert f"allowances: person {bad.pk}" in caplog.text
    assert "Bad" not in caplog.text and "172" not in caplog.text


class Feed:
    def people(self):
        return json.loads(SAMPLE.read_text())["people"]


def test_the_sync_works_the_sample_feed_out():
    run = hr_sync.sync(Feed())
    assert run.ok and run.message == ""
    by_id = {p.hr_employee_id: p for p in Person.objects.all()}
    assert _figures(by_id[101]) == [(Y27, D("138"), D("48"), "worked_out", False)]            # 23 days at 30 h
    assert _figures(by_id[102]) == [(Y27, D("200"), D("50"), "worked_out", False)]            # 8 weeks at 6 sessions
    assert _figures(by_id[103]) == [(Y27, D("225"), D("60"), "worked_out", False)]            # 30 days after 10 years
    assert not _rows(by_id[104]) and not _rows(by_id[105])                                    # no terms; no contract
    assert hr_sync.sync(Feed()).ok and Allowance.objects.count() == 3


def test_a_failed_refresh_is_on_the_runs_message_and_the_people_stand(monkeypatch):
    def boom(*args, **kwargs):
        raise RuntimeError("boom")
    monkeypatch.setattr(entitlement, "refresh", boom)
    run = hr_sync.sync(Feed())
    run.refresh_from_db()
    assert run.ok and run.message == "allowances failed; see the journal" and Person.objects.count() == 5


def test_one_persons_failure_is_on_the_runs_message_too(monkeypatch):
    monkeypatch.setattr(entitlement, "refresh", lambda today=None: entitlement.Refreshed(written=2, failed=1))
    run = hr_sync.sync(Feed())
    run.refresh_from_db()
    assert run.ok and run.message == "allowances failed; see the journal"


def test_refresh_runs_before_the_due_hours_changes(monkeypatch):
    order = []
    monkeypatch.setattr(entitlement, "refresh", lambda today=None: order.append("allowances") or entitlement.Refreshed(0, 0))
    monkeypatch.setattr(profiles, "apply_due_hours_changes", lambda today=None: order.append("hours"))
    hr_sync.sync(Feed())
    assert order == ["allowances", "hours"]


# --- the final review's fixes -----------------------------------------------------------------------

def _setting_off():
    setting = leave_settings.get()
    setting.allowances_need_checking = False
    setting.save()


def test_with_the_setting_off_a_dated_row_still_waits_for_its_days_per_week(all_teams_user):
    _setting_off()
    sam, _, new = _part_time_then_30_from_june()
    entitlement.refresh()
    first, dated = _rows(sam)
    assert not first.needs_checking                                       # the year's first row follows the setting
    assert dated.needs_checking and dated.checked_at is None             # the contract cannot give the days per week
    _check(dated, all_teams_user)
    new.weekly_amount = D("32")                                           # rewritten: it waits again
    new.save()
    entitlement.refresh()
    first, dated = _rows(sam)
    assert not first.needs_checking and dated.needs_checking and dated.weekly_hours == D("32")


def _gp(sessions="8"):
    """A salaried GP since 2020: 6 weeks of 8 sessions is 48 sessions, 200 h;
    eight bank holidays × 2 sessions is 16 sessions, 66.6667 h."""
    doc = make_person(first_name="Riley", is_gp=True, start_date=date(2020, 1, 6))
    make_contract(doc, sessions, "6", unit="sessions")
    return doc


def test_a_gp_figure_typed_to_two_places_is_adopted_at_the_contracts_exact_figure(all_teams_user):
    doc = _gp()
    make_allowance(doc, Y27, D("200.00"), D("66.67"))
    assert entitlement.refresh().written == 1
    (row,) = _rows(doc)
    assert (row.annual_hours, row.bank_holiday_hours, row.source, row.checked_by) == (D("200"), D("66.6667"), "worked_out", None)
    assert not row.needs_checking
    from leave.services import hours
    assert hours.from_hours(row.bank_holiday_hours) % hours.GP_SESSION == 0         # 16 whole sessions
    assert _audit(row)["bank_holiday_hours"] == ("66.67", "66.6667")
    assert entitlement.review(all_teams_user).differ == []


def test_a_gp_figure_typed_that_is_not_the_contracts_at_two_places_is_kept(all_teams_user):
    doc = _gp()
    make_allowance(doc, Y27, D("200.00"), D("66.50"))
    assert entitlement.refresh().written == 0
    assert _figures(doc) == [(Y27, D("200"), D("66.5"), "typed", False)]
    (item,) = entitlement.review(all_teams_user).differ
    assert item.shown.rule.bank_holiday == D("66.6667")


def test_a_worked_out_row_whose_contract_has_gone_stays_as_it_was(all_teams_user):
    sam = _sam()
    entitlement.refresh()
    _check(_rows(sam)[0], all_teams_user)
    sam.contracts.all().delete()
    assert entitlement.refresh().written == 0
    (row,) = _rows(sam)
    assert (row.annual_hours, row.source, row.checked_by) == (D("172.5"), "worked_out", all_teams_user)


def test_a_dated_rows_weekly_hours_follow_the_contracts_weekly_amount():
    sam, _, new = _part_time_then_30_from_june()
    entitlement.refresh()
    new.weekly_amount = D("32")
    new.save()
    entitlement.refresh()
    dated = _rows(sam)[1]
    assert (dated.from_day, dated.weekly_hours, dated.annual_hours, dated.source) == (JUNE, D("32"), D("147"), "worked_out")


def test_refresh_leaves_typed_rows_and_bookings_alone_and_lists_the_typed_figure_that_differs(all_teams_user, today):
    from datetime import time

    from leave.models import BookingDay
    from tests.factories import make_booking, make_entry
    today(date(2027, 2, 1))
    sam, _, _ = _part_time_then_30_from_june()
    first = make_allowance(sam, Y27, 110, 36)                                         # not the contract's 103.5
    dated = make_allowance(sam, Y27, 140, 48, from_day=JUNE, weekly_hours=D("30"), days_per_week=4)
    make_entry(sam, date(2027, 3, 2), start=time(9), finish=time(17), break_minutes=30)
    booking = make_booking(sam, date(2027, 3, 2))
    BookingDay.objects.create(booking=booking, day=date(2027, 3, 2), cost_seconds=27000, account="annual", source="rota")
    days = list(BookingDay.objects.values_list("pk", "day", "cost_seconds", "account"))
    entitlement.refresh()
    for row in (first, dated):
        kept = Allowance.objects.get(pk=row.pk)
        assert (kept.annual_hours, kept.bank_holiday_hours, kept.source, kept.weekly_hours, kept.days_per_week) == (
            row.annual_hours, row.bank_holiday_hours, "typed", row.weekly_hours, row.days_per_week)
    assert list(BookingDay.objects.values_list("pk", "day", "cost_seconds", "account")) == days
    assert not AuditEntry.objects.filter(model="people.allowance", object_id__in=[first.pk, dated.pk]).exists()
    differ = {(i.year, i.shown.row.pk) for i in entitlement.review(all_teams_user).differ}
    assert {(Y27, first.pk), (Y27, dated.pk)} <= differ


def test_every_contract_emptied_then_restored_rewrites_nothing_and_keeps_the_checks(all_teams_user):
    feed = json.loads(SAMPLE.read_text())["people"]

    class Sent:
        def __init__(self, records):
            self.records = records

        def people(self):
            return self.records
    assert hr_sync.sync(Sent(feed)).ok
    for row in Allowance.objects.all():
        _check(row, all_teams_user)
    before = list(Allowance.objects.order_by("pk").values_list("pk", "annual_hours", "bank_holiday_hours", "source", "checked_at", "checked_by"))
    audited = AuditEntry.objects.filter(model="people.allowance").count()
    emptied = [{**record, "contracts": []} for record in feed]
    assert hr_sync.sync(Sent(emptied)).ok
    assert not hr_sync.Contract.objects.exists()
    r = entitlement.review(all_teams_user)
    assert len(r.contracts) == 5 and r.to_check == []                     # the lists stay on: everyone has no contract now
    assert hr_sync.sync(Sent(feed)).ok
    assert list(Allowance.objects.order_by("pk").values_list("pk", "annual_hours", "bank_holiday_hours", "source", "checked_at", "checked_by")) == before
    assert AuditEntry.objects.filter(model="people.allowance").count() == audited


def test_a_leave_year_from_1_april_counts_the_bank_holidays_in_that_year(today):
    for row in BankHoliday.objects.filter(day__year=2027):
        make_bank_holiday(row.day.replace(year=2028), row.name)
    sam = _sam(leave_year_start="04-01")
    entitlement.refresh()
    april = date(2026, 4, 1)
    in_year = BankHoliday.objects.filter(day__gte=april, day__lte=date(2027, 3, 31)).count()
    rows = _rows(sam, april)
    assert [r.from_day for r in rows] == [april, date(2026, 6, 1)]        # 2026/27 ends after launch, so it is worked out
    assert rows[0].bank_holiday_hours == D(in_year) * D("7.5")
    assert rows[0].annual_hours == D("165")                               # no complete year on 1 April 2026: 22 days
    assert rows[1].annual_hours == D("172.5")                             # a year completed on 1 June 2026: 23 from then
    (nxt,) = _rows(sam, date(2027, 4, 1))
    assert nxt.bank_holiday_hours == D(BankHoliday.objects.filter(day__gte=date(2027, 4, 1), day__lte=date(2028, 3, 31)).count()) * D("7.5")


def test_a_contract_that_changes_on_the_leave_years_first_day_gives_one_period():
    sam = make_person(start_date=date(2025, 6, 1), weekly_hours=D("22.5"), days_per_week=3)
    make_contract(sam, "22.5", steps=RECEPTION, to_day=date(2026, 12, 31))
    make_contract(sam, "30", steps=RECEPTION, from_day=Y27)
    entitlement.refresh()
    assert _figures(sam) == [(Y27, D("138"), D("48"), "worked_out", False)]


# --- a step in service starts on the anniversary (amended December 2026) ----------------------------

def _first_year_in_2027():
    """Full time since 1 June 2026: 22 days until a year is completed on 1 June 2027, 23 after."""
    sam = make_person(start_date=date(2026, 6, 1), weekly_hours=D("37.5"), days_per_week=5)
    make_contract(sam, "37.5", steps=RECEPTION)
    return sam


def test_a_step_in_service_adds_a_row_from_the_anniversary(today):
    sam = _first_year_in_2027()
    entitlement.refresh()
    first, step = _rows(sam)
    assert (first.from_day, first.annual_hours) == (Y27, D("165"))
    assert (step.from_day, step.annual_hours, step.bank_holiday_hours) == (JUNE, D("172.5"), first.bank_holiday_hours)
    assert (step.weekly_hours, step.days_per_week, step.source) == (D("37.5"), 5, Allowance.Source.WORKED_OUT)
    notes = " ".join(AuditEntry.objects.filter(model="people.allowance", object_id=step.pk).values_list("note", flat=True))
    assert "23 days (1 complete year on 1 Jun 2027)" in notes             # the working says when the year was completed
    written = entitlement.refresh().written
    assert written == 0 and len(_rows(sam)) == 2                         # in step: a second read writes nothing


def test_the_year_is_shared_between_the_two_figures_by_weeks(today):
    from leave.services import prorata
    sam = _first_year_in_2027()
    entitlement.refresh()
    pr = prorata.allowance(sam, Y27, "annual")
    # 1 Jan to 31 May is 151 days, 22 weeks, at 165 h; the other 30 of the year's 52 at 172 h 30 min
    assert [(line.weeks, line.full_hours) for line in pr.lines] == [(22, D("165")), (30, D("172.5"))]
    assert pr.seconds == int(D("169.5") * 3600)                           # 69.81 + 99.52 = 169.33, to the half hour


def test_a_step_row_follows_the_checking_setting_unlike_a_change_of_contract(today):
    sam = _first_year_in_2027()
    entitlement.refresh()
    assert all(row.needs_checking for row in _rows(sam))                  # the setting is on: both wait
    Allowance.objects.all().delete()
    _setting_off()
    entitlement.refresh()
    first, step = _rows(sam)
    assert not first.needs_checking and not step.needs_checking           # the same contract: nothing for a manager to look at


def test_a_step_reached_in_a_leave_year_that_is_not_january(today):
    sam = make_person(start_date=date(2026, 9, 14), weekly_hours=D("37.5"), days_per_week=5, leave_year_start="04-01")
    make_contract(sam, "37.5", steps=RECEPTION)
    entitlement.refresh()
    assert [(r.from_day, r.annual_hours) for r in _rows(sam, date(2027, 4, 1))] == [(date(2027, 4, 1), D("165")), (date(2027, 9, 14), D("172.5"))]
