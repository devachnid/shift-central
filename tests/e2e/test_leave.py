"""Book leave from the grid's menu, see the tile and the shift gone, cancel
it, see the shift back. Signs in with a password as test_grid does."""

import pytest
from playwright.sync_api import expect

from tests import clock
from tests.factories import make_allowance, make_entry, make_person, make_team, make_team_manager, make_type, make_user_for

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.e2e, pytest.mark.today(clock.LATE_2026)]
MON = "2027-03-01"


@pytest.fixture
def manager(live_server):
    from datetime import date, time
    from decimal import Decimal
    # A transactional test empties the tables when it ends, seeded types
    # included, so make sure this one has the type it books.
    make_type("Holiday")
    team = make_team("Reception")
    lead = make_person(first_name="Lead", team=team)
    make_team_manager(lead, team)
    user = make_user_for(lead, password="pw")
    nina = make_person(first_name="Nina", team=team, start_date=date(2020, 1, 6), weekly_hours=Decimal("37.5"), days_per_week=5)
    make_allowance(nina, date(2027, 1, 1), Decimal("172.5"), 60)
    make_entry(nina, date(2027, 3, 1), start=time(9), finish=time(17), break_minutes=30)
    return user


def _sign_in(page, live_server, user):
    page.goto(f"{live_server.url}/accounts/login/?next=/rota/?from={MON}")
    page.fill("input[name=username]", user.email)
    page.fill("input[name=password]", "pw")
    page.click("button[type=submit]")
    page.wait_for_selector("table.rota-grid")


def test_book_from_the_menu_then_cancel(page, live_server, manager):
    _sign_in(page, live_server, manager)
    nina_mon = page.locator("tr:has(th.rota-name:has-text('Nina')) td").first
    expect(nina_mon.locator(".tile-shift")).to_have_count(1)
    nina_mon.click(button="right")
    page.click(".rota-menu >> text=Time off…")
    page.wait_for_selector("#dialog form")
    page.select_option("#dialog select[name=type]", label="Holiday")
    page.click("#dialog button.btn-dark")
    expect(nina_mon.locator(".tile-leave")).to_have_text("Holiday")
    expect(nina_mon.locator(".tile-shift")).to_have_count(0)
    nina_mon.click(button="right")
    page.click(".rota-menu >> text=Cancel time off")
    page.wait_for_selector("#dialog form")
    page.click("#dialog button.btn-dark")
    expect(nina_mon.locator(".tile-shift")).to_have_count(1)
    expect(nina_mon.locator(".tile-leave")).to_have_count(0)


def _open_add(page, live_server, manager):
    _sign_in(page, live_server, manager)
    page.locator("tr:has(th.rota-name:has-text('Nina')) td").first.click(button="right")
    page.click(".rota-menu >> text=Time off…")
    page.wait_for_selector("#dialog form")
    page.select_option("#dialog select[name=type]", label="Holiday")
    expect(page.locator("#dialog table.preview-table")).to_contain_text("1 Mar")


# The dates typed below have the same day and month, so the tests read the
# same whichever of the two the browser's date box takes first.

def test_typing_a_date_is_not_interrupted_part_way_through(page, live_server, manager):
    """A date box redraws the dialog when its date changes, and it changes
    at every key that leaves a whole date, and at the first digit of the
    year. The redraw used to take the typist out of the box, or put the
    caret back at its start, with the date unfinished."""
    _open_add(page, live_server, manager)
    first = page.locator("#id_first_day")
    first.evaluate("el => { el.dataset.sameBox = 'yes'; }")
    first.focus()
    page.keyboard.type("03032027", delay=450)                    # slowly: each redraw lands between two keys
    expect(first).to_have_value("2027-03-03")
    expect(first).to_be_focused()
    expect(first).to_have_attribute("data-same-box", "yes")      # the box typed into was never replaced
    expect(page.locator("#dialog .field-error")).to_contain_text("last day is before the first")   # and the dialog was redrawn around it


def test_typing_on_into_the_next_date_keeps_what_was_typed(page, live_server, manager):
    """The redraw for the first date lands while the second is being typed:
    the box in use is left as it is, and the answer shown is the last one."""
    _open_add(page, live_server, manager)
    page.locator("#id_first_day").focus()
    page.keyboard.type("03032027", delay=40)
    page.locator("#id_last_day").focus()                         # (Tab stops at the box's calendar button first)
    page.keyboard.type("04042027", delay=200)
    expect(page.locator("#id_first_day")).to_have_value("2027-03-03")
    expect(page.locator("#id_last_day")).to_have_value("2027-04-04")
    expect(page.locator("#id_last_day")).to_be_focused()
    expect(page.locator("#dialog table.preview-table")).to_contain_text("4 Apr")
    expect(page.locator("#dialog .flash-error")).to_have_count(0)


def test_typing_a_date_into_an_empty_box_gets_to_the_end_of_the_year(page, live_server, manager):
    """Add time off + on the Time off page opens with nothing filled in.
    The first digit of the year makes a date of its own (the year 2), or
    empties the box for a moment: neither is sent. Nor is the finished date
    while the staff member and type are still to choose: the browser would
    refuse the form and move to the first of them."""
    _sign_in(page, live_server, manager)
    page.goto(f"{live_server.url}/time-off/")
    page.click("text=Add time off +")
    page.wait_for_selector("#dialog form")
    first = page.locator("#id_first_day")
    expect(first).to_have_value("")
    first.focus()
    page.keyboard.type("03032027", delay=450)
    expect(first).to_have_value("2027-03-03")
    expect(first).to_be_focused()


def test_typing_the_rotas_from_date_waits_for_enter(page, live_server, manager):
    """The Rota's "from" box loads the page again when its date changes.
    Typed, it waits for Enter (or for the typist to leave the box): the day
    alone already makes a date, and used to load the page mid-way."""
    _sign_in(page, live_server, manager)
    page.evaluate("() => { window.samePage = true; }")
    box = page.locator("input[name=from]")
    box.focus()
    page.keyboard.type("05052027", delay=150)
    page.wait_for_timeout(600)
    assert page.evaluate("() => window.samePage") is True and "2027-05-05" not in page.url
    expect(box).to_have_value("2027-05-05")
    # The new page fetches its grid once it has loaded. Wait for that answer
    # too: a test that ends while the server is still reading for it cannot
    # empty the database afterwards.
    with page.expect_response(lambda r: "/rota/api/window/" in r.url) as grid:
        page.keyboard.press("Enter")
        page.wait_for_url("**from=2027-05-05**")
    grid.value.finished()


def test_typing_dates_on_the_request_page_reloads_only_once_both_are_in(page, live_server, manager):
    """Request time off is a page, and its preview loads the page again. A
    typed date waits until the typist leaves the box, and nothing is sent
    while the other date is still empty."""
    _sign_in(page, live_server, manager)
    page.goto(f"{live_server.url}/time-off/request/")
    page.select_option("select[name=type]", label="Holiday")
    page.evaluate("() => { window.samePage = true; }")
    page.locator("#id_first_day").focus()
    page.keyboard.type("03032027", delay=150)
    page.locator("#id_last_day").focus()
    page.keyboard.type("03032027", delay=150)
    page.wait_for_timeout(500)
    assert page.evaluate("() => window.samePage") is True         # still the page the dates were typed on
    expect(page.locator("#id_first_day")).to_have_value("2027-03-03")
    expect(page.locator("#id_last_day")).to_have_value("2027-03-03")
    page.locator("select[name=part]").focus()                     # leaving the box sends the preview
    expect(page.locator("table.preview-table")).to_contain_text("3 Mar")
    assert page.evaluate("() => window.samePage") is None


def test_typing_a_days_hours_updates_the_total_and_the_balance(page, live_server, manager):
    """The total and the balance under the days used to keep the figures
    they opened with, whatever was typed against a day."""
    _open_add(page, live_server, manager)
    preview = page.locator("#dialog table.preview-table")
    expect(preview.locator("tfoot td").nth(1)).to_have_text("7 h 30 min")            # Nina's 9 to 5 with a half-hour break
    expect(page.locator("#dialog")).to_contain_text("after 225 h")                   # 172.5 h and 60 carried over
    box = page.locator("#cost_2027-03-01")
    box.evaluate("el => { el.dataset.sameBox = 'yes'; }")
    box.focus()
    page.keyboard.type("4:00", delay=60)
    expect(preview.locator("tfoot td").nth(1)).to_have_text("4 h")
    expect(page.locator("#dialog")).to_contain_text("after 228 h 30 min")
    expect(box).to_have_value("4:00")
    expect(box).to_be_focused()
    expect(box).to_have_attribute("data-same-box", "yes")               # redrawn around the box in use
    page.click("#dialog button.btn-dark")
    expect(page.locator("tr:has(th.rota-name:has-text('Nina')) td").first.locator(".tile-leave")).to_have_text("Holiday")
