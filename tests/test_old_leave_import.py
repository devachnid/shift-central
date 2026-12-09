"""import_old_leave: approved future leave from the old leave system's CSV
export, booked once through bookings.book."""

import io
from datetime import date
from decimal import Decimal as D

import pytest
from django.core import mail
from django.core.management import CommandError, call_command

from leave.models import Booking, BookingDay
from leave.services import hours, old_import
from tests import clock
from tests.factories import make_booking, make_entry, make_person, make_type, make_user_for

pytestmark = [pytest.mark.django_db, pytest.mark.today(clock.LATE_2026)]

HEADER = ("id;user_id;start;end;leave_type_id;duration;duration_TOIL;comments;approved;active;"
          "created_at;updated_at;deleted_at;Leave description;name")
NULL = "\\0"


def line(old_id, name, start, end, duration, kind="Annual Leave", comment="Holiday approved", approved=1, deleted=NULL):
    stamp = "2026-10-27 09:17:28"
    return (f"{old_id};27;{start};{end};1;{duration};{NULL};{comment};{approved};1;"
            f"{stamp};{stamp};{deleted};{kind};{name}")


def export(*lines):
    return "\r\n".join([HEADER, *lines]) + "\r\n"


@pytest.fixture
def boss():
    return make_user_for(make_person(first_name="Boss", last_name="Lee"), is_all_teams_manager=True)


@pytest.fixture
def sam():
    make_type("Holiday")
    return make_person(first_name="Sam", last_name="Patel", weekly_hours=D("37.5"), days_per_week=5)


@pytest.fixture
def gp():
    make_type("Holiday")
    return make_person(first_name="Asha", last_name="Rao", is_gp=True)


def outcomes(lines):
    return [(row.old_id, row.outcome) for row in lines]


# --- reading the file -----------------------------------------------------

def test_a_file_with_another_header_is_refused():
    with pytest.raises(old_import.FileError, match="first line"):
        old_import.read("name;start;end\r\nSam;2027-01-04;2027-01-05\r\n")


def test_a_comment_with_a_line_break_or_a_semicolon_stays_one_row():
    rows = old_import.read(export(
        line(1, "Sam Patel", "2027-04-26 00:00:00", "2027-04-28 00:00:00", "4.00", comment="Holiday approved. Hayley   \n"),
        line(2, "Sam Patel", "2027-05-04 00:00:00", "2027-05-05 00:00:00", "7.50", comment="one; two")))
    assert [(r.old_id, r.comment, r.name) for r in rows] == [(1, "Holiday approved. Hayley", "Sam Patel"), (2, "one; two", "Sam Patel")]


def test_a_file_saved_with_plain_line_ends_reads_the_same():
    text = export(line(1, "Sam Patel", "2027-04-26 00:00:00", "2027-04-28 00:00:00", "15.00")).replace("\r\n", "\n")
    assert [r.old_id for r in old_import.read(text)] == [1]


# --- what is booked -------------------------------------------------------

def test_the_end_is_the_morning_after_the_last_day(boss, sam):
    out = old_import.run(boss, export(line(7, "Sam Patel", "2027-01-18 00:00:00", "2027-01-23 00:00:00", "37.50", comment="approved SE")))
    b = Booking.objects.get()
    assert (b.person, b.type.name, b.first_day, b.last_day, b.part, b.status) == (sam, "Holiday", date(2027, 1, 18), date(2027, 1, 22), "whole", "approved")
    assert b.manager_note == "Old leave system no. 7. approved SE" and b.decided_by == boss
    assert outcomes(out) == [(7, "booked")]


def test_a_name_matches_whatever_its_capitals_and_spaces(boss, sam):
    old_import.run(boss, export(line(7, "sam  patel ", "2027-01-18 00:00:00", "2027-01-19 00:00:00", "7.50")))
    assert Booking.objects.get().person == sam


def test_a_match_names_the_person_by_email(boss, sam):
    out = old_import.run(boss, export(line(7, "Sammy P", "2027-01-18 00:00:00", "2027-01-19 00:00:00", "7.50")), matches={"Sammy P": sam.email.upper()})
    assert outcomes(out) == [(7, "booked")] and Booking.objects.get().person == sam


def test_the_old_types_map_to_the_types_here(boss, sam):
    make_type("TOIL", draws_from="toil")
    make_type("Unpaid leave")
    old_import.run(boss, export(
        line(1, "Sam Patel", "2027-01-04 00:00:00", "2027-01-05 00:00:00", "7.50", kind="Annual Leave"),
        line(2, "Sam Patel", "2027-01-05 00:00:00", "2027-01-06 00:00:00", "7.50", kind="TOIL"),
        line(3, "Sam Patel", "2027-01-06 00:00:00", "2027-01-07 00:00:00", "7.50", kind="Unpaid leave")))
    assert list(Booking.objects.order_by("first_day").values_list("type__name", flat=True)) == ["Holiday", "TOIL", "Unpaid leave"]


def test_a_gp_is_fixed_at_the_old_sessions_at_4h10_each(boss, gp):
    out = old_import.run(boss, export(line(9, "Asha Rao", "2027-05-24 00:00:00", "2027-05-26 00:00:00", "4.00")))
    days = list(BookingDay.objects.order_by("day").values_list("day", "cost_seconds", "source"))
    assert days == [(date(2027, 5, 24), 2 * hours.GP_SESSION, "override"), (date(2027, 5, 25), 2 * hours.GP_SESSION, "override")]
    assert out[0].outcome == "booked" and not out[0].check
    assert "16 h 40 min" in out[0].detail and "2 sessions a day" in out[0].detail


def test_a_gp_whose_sessions_do_not_split_into_whole_days_is_left(boss, gp):
    out = old_import.run(boss, export(line(9, "Asha Rao", "2027-05-24 00:00:00", "2027-05-26 00:00:00", "3.00")))
    assert outcomes(out) == [(9, "left")] and "whole sessions a day" in out[0].detail
    assert not Booking.objects.exists()


def test_others_are_costed_here_and_a_different_old_figure_is_flagged(boss, sam):
    make_entry(sam, date(2027, 1, 4))                         # 8 h 15 min on the rota that Monday
    out = old_import.run(boss, export(
        line(1, "Sam Patel", "2027-01-04 00:00:00", "2027-01-05 00:00:00", "8.25"),
        line(2, "Sam Patel", "2027-01-11 00:00:00", "2027-01-12 00:00:00", "9.00")))   # no rota that week: an average day
    assert [(r.old_id, r.outcome, r.check) for r in out] == [(1, "booked", False), (2, "booked", True)]
    assert "7 h 30 min" in out[1].detail and "9 h" in out[1].detail and "average day" in out[1].detail


def test_a_row_that_needs_an_average_day_nobody_can_work_out_is_left(boss, sam):
    make_type("Holiday")
    kim = make_person(first_name="Kim", last_name="Ng", weekly_hours=D("30"))            # no days per week
    make_entry(kim, date(2027, 1, 4))                                                       # that week has a rota
    out = old_import.run(boss, export(
        line(1, "Kim Ng", "2027-01-04 00:00:00", "2027-01-05 00:00:00", "8.25"),          # costed from the rota
        line(2, "Kim Ng", "2027-01-11 00:00:00", "2027-01-12 00:00:00", "7.50")))         # no rota: needs the average day
    assert outcomes(out) == [(1, "booked"), (2, "left")]
    assert "days per week" in out[1].detail and "run this again" in out[1].detail
    assert Booking.objects.count() == 1


def test_no_email_goes_out(boss, sam, django_capture_on_commit_callbacks):
    make_user_for(make_person(first_name="Lead", last_name="Kay"), is_all_teams_manager=True)
    with django_capture_on_commit_callbacks(execute=True):
        old_import.run(boss, export(line(2, "Sam Patel", "2027-01-11 00:00:00", "2027-01-12 00:00:00", "7.50")))
    assert Booking.objects.count() == 1 and BookingDay.objects.get().placeholder
    assert mail.outbox == []


# --- what is left ---------------------------------------------------------

def test_deleted_unapproved_timed_and_skipped_rows_are_not_booked(boss, sam):
    out = old_import.run(boss, export(
        line(1, "Sam Patel", "2027-01-04 00:00:00", "2027-01-05 00:00:00", "7.50", deleted="2026-12-03 10:08:16"),
        line(2, "Sam Patel", "2027-01-05 00:00:00", "2027-01-06 00:00:00", "7.50", approved=0),
        line(3, "Sam Patel", "2027-03-04 12:00:00", "2027-03-06 00:00:00", "11.00"),
        line(4, "Sam Patel", "2027-01-07 00:00:00", "2027-01-08 00:00:00", "7.50")), skip=[4])
    assert outcomes(out) == [(1, "deleted"), (2, "left"), (3, "left"), (4, "left")]
    assert "not approved" in out[1].detail and "12:00" in out[2].detail and "--skip" in out[3].detail
    assert not Booking.objects.exists()


def test_leave_already_gone_is_left_and_leave_under_way_is_booked(boss, sam):
    out = old_import.run(boss, export(
        line(1, "Sam Patel", "2026-10-05 00:00:00", "2026-10-07 00:00:00", "15.00"),      # ended in October; today is 2 Nov 2026
        line(2, "Sam Patel", "2026-10-30 00:00:00", "2026-11-03 00:00:00", "15.00")))     # its last day is today
    assert outcomes(out) == [(1, "left"), (2, "booked")] and "in the past" in out[0].detail and "6 Oct 2026" in out[0].detail
    assert [b.last_day for b in Booking.objects.all()] == [date(2026, 11, 2)]


def test_an_unknown_name_or_type_is_left_and_says_why(boss, sam):
    out = old_import.run(boss, export(
        line(1, "Nobody Here", "2027-01-04 00:00:00", "2027-01-05 00:00:00", "7.50"),
        line(2, "Sam Patel", "2027-01-05 00:00:00", "2027-01-06 00:00:00", "7.50", kind="Sabbatical")))
    assert outcomes(out) == [(1, "left"), (2, "left")]
    assert "Nobody Here" in out[0].detail and "--match" in out[0].detail and "Sabbatical" in out[1].detail


def test_two_people_of_one_name_are_left_for_a_match(boss, sam):
    make_person(first_name="Sam", last_name="Patel")
    out = old_import.run(boss, export(line(1, "Sam Patel", "2027-01-04 00:00:00", "2027-01-05 00:00:00", "7.50")))
    assert outcomes(out) == [(1, "left")] and "2 people" in out[0].detail


def test_the_importers_own_leave_is_left(boss):
    make_type("Holiday")
    out = old_import.run(boss, export(line(1, "Boss Lee", "2027-01-04 00:00:00", "2027-01-05 00:00:00", "7.50")))
    assert outcomes(out) == [(1, "left")] and "their own" in out[0].detail


def test_leave_that_overlaps_a_booking_here_is_left(boss, sam):
    make_booking(sam, date(2027, 1, 4))
    out = old_import.run(boss, export(line(1, "Sam Patel", "2027-01-04 00:00:00", "2027-01-06 00:00:00", "15.00")))
    assert outcomes(out) == [(1, "left")] and "already booked" in out[0].detail
    assert Booking.objects.count() == 1


def test_a_second_run_books_nothing_twice(boss, sam):
    text = export(line(1, "Sam Patel", "2027-01-04 00:00:00", "2027-01-05 00:00:00", "7.50"),
                  line(2, "Sam Patel", "2027-01-11 00:00:00", "2027-01-12 00:00:00", "7.50"))
    old_import.run(boss, text)
    Booking.objects.filter(first_day=date(2027, 1, 11)).update(status="cancelled")     # cancelled here since: it stays cancelled
    out = old_import.run(boss, text + line(3, "Sam Patel", "2027-01-18 00:00:00", "2027-01-19 00:00:00", "7.50") + "\r\n")
    assert outcomes(out) == [(1, "already"), (2, "already"), (3, "booked")]
    assert Booking.objects.count() == 3


def test_a_dry_run_keeps_nothing_and_reports_the_same(boss, sam):
    text = export(line(1, "Sam Patel", "2027-01-04 00:00:00", "2027-01-05 00:00:00", "7.50"))
    dry = old_import.run(boss, text, dry_run=True)
    assert not Booking.objects.exists() and not BookingDay.objects.exists()
    assert [(r.outcome, r.detail) for r in dry] == [(r.outcome, r.detail) for r in old_import.run(boss, text)]


# --- the command ----------------------------------------------------------

def run_command(tmp_path, text, *args):
    path = tmp_path / "old.csv"
    path.write_bytes(text.encode())
    out = io.StringIO()
    call_command("import_old_leave", "--file", str(path), *args, stdout=out)
    return out.getvalue()


def test_the_command_says_what_it_did(tmp_path, boss, sam):
    text = export(line(1, "Sam Patel", "2027-01-04 00:00:00", "2027-01-05 00:00:00", "7.50"),
                  line(2, "Sam Patel", "2027-01-05 00:00:00", "2027-01-06 00:00:00", "7.50", approved=0),
                  line(3, "Sam Patel", "2027-01-06 00:00:00", "2027-01-07 00:00:00", "7.50", deleted="2026-12-03 10:08:16"))
    said = run_command(tmp_path, text, "--as", boss.email)
    assert "Booked, 1:" in said and "1  Sam Patel, Holiday, 4 Jan 2027" in said
    assert "Left for you to enter by hand, 1:" in said and "not approved" in said
    assert "1 deleted in the old system" in said
    assert Booking.objects.count() == 1


def test_the_commands_dry_run_says_so_and_keeps_nothing(tmp_path, boss, sam):
    said = run_command(tmp_path, export(line(1, "Sam Patel", "2027-01-04 00:00:00", "2027-01-05 00:00:00", "7.50")), "--as", boss.email, "--dry-run")
    assert said.startswith("Dry run: nothing has been changed.") and "Would book, 1:" in said
    assert not Booking.objects.exists()


def test_the_command_takes_skips_and_matches(tmp_path, boss, sam):
    text = export(line(1, "Sammy P", "2027-01-04 00:00:00", "2027-01-05 00:00:00", "7.50"),
                  line(2, "Sam Patel", "2027-01-05 00:00:00", "2027-01-06 00:00:00", "7.50"))
    run_command(tmp_path, text, "--as", boss.email, "--match", f"Sammy P={sam.email}", "--skip", "2")
    assert [b.first_day for b in Booking.objects.all()] == [date(2027, 1, 4)]


def test_the_command_refuses_someone_who_is_not_an_all_teams_manager(tmp_path, sam):
    user = make_user_for(sam)
    with pytest.raises(CommandError, match="all-teams manager"):
        run_command(tmp_path, export(), "--as", user.email)
    with pytest.raises(CommandError, match="No login"):
        run_command(tmp_path, export(), "--as", "nobody@example.org")


def test_the_command_refuses_a_file_that_is_not_the_export(tmp_path, boss):
    with pytest.raises(CommandError, match="first line"):
        run_command(tmp_path, "a;b;c\r\n", "--as", boss.email)


def test_the_command_says_where_the_file_must_be_when_it_cannot_read_it(boss, monkeypatch):
    from pathlib import Path

    def refuse(self, *args, **kwargs):
        raise PermissionError(13, "Permission denied")

    monkeypatch.setattr(Path, "read_text", refuse)
    with pytest.raises(CommandError, match="/var/lib/shift-central"):
        call_command("import_old_leave", "--file", "/root/old.csv", "--as", boss.email)


def test_the_command_says_so_when_the_file_is_not_there(tmp_path, boss):
    with pytest.raises(CommandError, match="Could not read .*missing.csv"):
        call_command("import_old_leave", "--file", str(tmp_path / "missing.csv"), "--as", boss.email)
