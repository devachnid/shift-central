"""The island, end to end: type a shift, see it, drag it, copy a block,
mark overtime, undo. Signs in with a password: HR is not configured under
pytest, so the password form is open."""

import os

import pytest
from playwright.sync_api import expect

from tests.factories import make_department, make_person, make_team, make_team_manager, make_user_for

pytestmark = [pytest.mark.django_db(transaction=True), pytest.mark.e2e]
MON = "2027-03-01"


@pytest.fixture
def manager(live_server):
    team = make_team("Reception")
    lead = make_person(first_name="Lead", team=team)
    make_team_manager(lead, team)
    user = make_user_for(lead, password="pw")
    make_person(first_name="Nina", team=team)
    make_person(first_name="Omar", team=team)
    make_department("Reception PMC")
    return user


def _sign_in(page, live_server, user):
    page.goto(f"{live_server.url}/accounts/login/?next=/rota/?from={MON}")
    page.fill("input[name=username]", user.email)
    page.fill("input[name=password]", "pw")
    page.click("button[type=submit]")
    page.wait_for_selector("table.rota-grid")


def test_type_drag_copy_overtime_undo(page, live_server, manager):
    _sign_in(page, live_server, manager)
    nina_mon = page.locator("tr:has(th.rota-name:has-text('Nina')) td").first
    nina_mon.click()
    page.keyboard.type("08:00-16:15 1 hour break Reception PMC")
    page.keyboard.press("Enter")
    tile = nina_mon.locator(".tile-shift")
    tile.wait_for()
    assert "08:00–16:15" in tile.inner_text() and "1 hour break" in tile.inner_text()

    # Drag Monday's tile to Tuesday.
    nina_tue = page.locator("tr:has(th.rota-name:has-text('Nina')) td").nth(1)
    nina_mon.click()
    nina_mon.hover()
    page.mouse.down()
    nina_tue.hover()
    nina_tue.hover()
    page.mouse.up()
    nina_tue.locator(".tile-shift").wait_for()
    assert nina_mon.locator(".tile-shift").count() == 0

    # Copy Tuesday onto Omar's Wednesday.
    nina_tue.click()
    page.keyboard.press("Control+C")
    omar_wed = page.locator("tr:has(th.rota-name:has-text('Omar')) td").nth(2)
    omar_wed.click()
    page.keyboard.press("Control+V")
    omar_wed.locator(".tile-shift").wait_for()

    # Mark it TOIL from the menu.
    omar_wed.click(button="right")
    page.click(".rota-menu button:has-text('Add')")
    page.click(".rota-menu-sub button:has-text('Overtime')")
    page.click(".rota-menu-sub .rota-menu-sub button:has-text('TOIL')")
    omar_wed.locator(".tile.is-overtime").wait_for()

    # Undo twice: the TOIL mark, then the paste.
    omar_wed.click()
    page.keyboard.press("Control+Z")
    expect(page.locator(".tile.is-overtime")).to_have_count(0)
    page.keyboard.press("Control+Z")
    expect(omar_wed.locator(".tile-shift")).to_have_count(0)


def test_the_right_click_menu_opens_at_the_pointer(page, live_server, manager):
    # Preact 11 drops a bare number in a style object, so the menu's left and
    # top were lost and it sat under the grid, far from the click.
    _sign_in(page, live_server, manager)
    cell = page.locator("tr:has(th.rota-name:has-text('Omar')) td").nth(2)
    box = cell.bounding_box()
    x, y = box["x"] + box["width"] / 2, box["y"] + box["height"] / 2
    page.mouse.click(x, y, button="right")
    menu = page.locator(".rota-menu").bounding_box()
    assert abs(menu["x"] - x) < 2 and abs(menu["y"] - y) < 2, (menu, x, y)


def test_hours_against_contract_under_the_name_follow_the_typing(page, live_server, manager):
    from people.models import Person
    Person.objects.filter(first_name="Nina").update(weekly_hours="15")
    _sign_in(page, live_server, manager)
    name = page.locator("th.rota-name:has-text('Nina')")
    hours = name.locator(".rota-hours")
    expect(hours).to_contain_text("0h / 15h")
    expect(hours.locator(".rota-hours-warn")).to_have_attribute("aria-label", "under contracted hours")
    cells = page.locator("tr:has(th.rota-name:has-text('Nina')) td")
    for i in (0, 1):
        cells.nth(i).click()
        page.keyboard.type("08:00-16:00 30 min break")
        page.keyboard.press("Enter")
        cells.nth(i).locator(".tile-shift").wait_for()
    expect(hours).to_have_text("15h / 15h")                      # 2 × 7h 30m: the warning has gone
    assert "matches" in hours.get_attribute("title")
    cells.nth(2).click()
    page.keyboard.type("09:00-11:00")
    page.keyboard.press("Enter")
    expect(hours).to_contain_text("17h / 15h")
    expect(hours.locator(".rota-hours-warn")).to_have_attribute("aria-label", "over contracted hours")
    assert page.locator("th.rota-name:has-text('Lead') .rota-hours").count() == 0     # not a row this manager schedules
    if os.environ.get("E2E_SHOT"):
        page.screenshot(path=os.environ["E2E_SHOT"])


def test_a_staffing_rule_is_set_in_settings_and_its_alert_follows_the_typing(page, live_server, manager):
    _sign_in(page, live_server, manager)
    page.goto(f"{live_server.url}/settings/staffing-rules/")
    page.click("text=Add rule +")
    page.select_option("#id_team", label="Reception")
    page.select_option("#id_kind", "start_by")
    page.fill("#id_minimum", "1")
    page.fill("#id_time", "08:00")
    if os.environ.get("E2E_SHOT"):
        page.screenshot(path=os.environ["E2E_SHOT"].replace(".png", "-dialog.png"))
    page.click("button:has-text('Add rule')")
    expect(page.locator("table.table")).to_contain_text("At least 1 starting by 08:00")

    page.goto(f"{live_server.url}/rota/?from={MON}")
    page.wait_for_selector("table.rota-grid")
    monday = page.locator("table.rota-grid thead th").nth(1)
    mark = monday.locator(".rota-alert-mark")
    expect(mark).to_have_attribute("aria-label", "1 staffing rule not met")
    mark.click()
    expect(monday.locator(".rota-alert-list")).to_have_text("Reception: 0 of 1 starting by 08:00")
    if os.environ.get("E2E_SHOT"):
        page.screenshot(path=os.environ["E2E_SHOT"])
    expect(page.locator("table.rota-grid thead th").nth(6).locator(".rota-alert-mark")).to_have_count(0)   # Saturday: not one of its days
    cell = page.locator("tr:has(th.rota-name:has-text('Nina')) td").first
    cell.click()
    page.keyboard.type("08:00-16:00")
    page.keyboard.press("Enter")
    expect(mark).to_have_count(0)                                    # met: the warning goes without a reload
    expect(page.locator("table.rota-grid thead th").nth(2).locator(".rota-alert-mark")).to_have_count(1)   # Tuesday still short
