"""The FindMyShift-style shell: navy side panel, flyouts, top bar, and only
this release's items."""

import re

import pytest
from django.test import Client

from tests.factories import make_person, make_team, make_team_manager, make_user_for

pytestmark = pytest.mark.django_db
# A tag that loads something (script, stylesheet, image, frame) from another
# origin. Plain links out, such as Help, load nothing.
ROOT_URL = re.compile(r"""<(?:script|link|img|iframe|source|video|audio)\b[^>]*\b(?:href|src)=["']https?://""")


def _client_for(person, **kw):
    c = Client()
    c.force_login(make_user_for(person, **kw))
    return c


def test_staff_see_staff_and_nothing_managerial():
    body = _client_for(make_person()).get("/staff/").content.decode()
    assert 'data-nav="staff"' in body
    assert 'data-nav="departments"' not in body and 'data-nav="activity"' not in body
    assert "Log out" in body


def test_team_managers_see_departments_and_the_activity_log_not_login_logs():
    nursing = make_team("Nursing")
    lead = make_person(team=nursing)
    make_team_manager(lead, nursing)
    body = _client_for(lead).get("/staff/").content.decode()
    assert 'data-nav="departments"' in body and 'href="/activity/"' in body
    assert 'href="/activity/logins/"' not in body


def test_all_teams_managers_see_everything_in_this_release():
    body = _client_for(make_person(), is_all_teams_manager=True).get("/staff/").content.decode()
    for item in ("rota", "time-off", "staff", "departments", "activity", "reports", "settings", "messages"):
        assert f'data-nav="{item}"' in body
    assert 'href="/activity/logins/"' in body


def test_the_page_pulls_nothing_from_another_origin():
    body = _client_for(make_person()).get("/staff/").content.decode()
    assert not ROOT_URL.search(body)
    assert "fonts.googleapis" not in body


def test_the_top_bar_carries_the_page_title_and_the_dialog_target():
    body = _client_for(make_person()).get("/staff/").content.decode()
    assert '<h1 class="topbar-title">Staff</h1>' in body
    assert 'id="dialog"' in body


def test_the_logo_and_brand_colours_are_in_place():
    from pathlib import Path
    tokens = Path("static/css/tokens.css").read_text()
    for colour in ("#143D5C", "#F2A33A", "#DDE7EE"):
        assert colour in tokens
    body = _client_for(make_person()).get("/staff/").content.decode()
    assert "img/logo-dark.svg" in body


def test_the_login_page_uses_the_shell_without_the_side_panel(client):
    body = client.get("/accounts/login/").content.decode()
    assert "auth-card" in body and 'class="sidebar"' not in body


# --- error pages --------------------------------------------------------------

def test_a_missing_page_says_so_even_signed_out(client):
    assert "Page not found" in client.get("/no/such/page/").content.decode()


def test_the_500_page_renders_without_any_context():
    from django.template.loader import render_to_string
    assert "Something went wrong" in render_to_string("500.html")


def test_the_403_page_renders_for_a_signed_out_visitor():
    from django.contrib.auth.models import AnonymousUser
    from django.template.loader import render_to_string
    assert "You can't open that" in render_to_string("403.html", {"user": AnonymousUser()})


def test_the_403_page_renders_inside_the_shell_when_signed_in():
    from django.template.loader import render_to_string
    user = make_user_for(make_person())
    body = render_to_string("403.html", {"user": user, "nav_items": []})
    assert "You can't open that" in body and 'class="sidebar"' in body


def test_the_sidebar_names_its_links_and_the_dialog_is_labelled():
    body = _client_for(make_person()).get("/staff/").content.decode()
    assert 'aria-label="Staff"' in body and 'aria-label="Log out"' in body
    assert 'aria-labelledby="dialog-title"' in body


def _flyouts(body):
    """{section key: the hrefs in its fly-out}, read from the side panel."""
    out = {}
    for key, rest in re.findall(r'<div class="nav-item[^"]*" data-nav="([\w-]+)">(.*?)</div>\s*(?=<div class="nav-item|</nav>)', body, re.S):
        flyout = re.search(r'<div class="nav-flyout">(.*)', rest, re.S)
        heading = re.search(r'<a class="nav-link" href="([^"]+)"', rest).group(1)
        out[key] = (heading, re.findall(r'href="([^"]+)"', flyout.group(1)) if flyout else [])
    return out


@pytest.mark.parametrize("manager", [False, True])
def test_a_section_with_a_fly_out_lists_the_page_its_heading_opens(manager):
    """Staff used to be reached from the heading and Allowances from the
    fly-out; Rota the same. Every page of a section is now in its fly-out."""
    body = _client_for(make_person(), is_all_teams_manager=manager).get("/staff/").content.decode()
    flyouts = _flyouts(body)
    assert "rota" in flyouts and "notices" in flyouts
    for key, (heading, links) in flyouts.items():
        assert not links or heading in links, key
    assert flyouts["rota"][1][0] == "/rota/"
    if manager:
        assert flyouts["staff"][1] == ["/staff/", "/staff/allowances/"]
    else:
        assert flyouts["staff"][1] == []            # one page: no fly-out


def test_the_phone_menu_does_not_list_a_sections_own_page_twice():
    body = _client_for(make_person(), is_all_teams_manager=True).get("/staff/").content.decode()
    menu = body[body.index('class="phone-menu-panel"'):]
    assert menu.count('href="/staff/"') == 1 and menu.count('href="/rota/"') == 1
    assert 'class="phone-menu-link" href="/staff/allowances/"' in menu


def test_help_opens_the_help_site_in_a_new_tab(settings):
    settings.HELP_URL = "https://help.example.org/"
    body = _client_for(make_person()).get("/staff/").content.decode()
    # Once in the side panel's foot, once in the phone's Menu.
    assert body.count('href="https://help.example.org/" target="_blank" rel="noopener"') == 2
    assert 'aria-label="Help (opens in a new tab)"' in body


def test_no_help_link_when_the_setting_is_empty(settings):
    settings.HELP_URL = ""
    body = _client_for(make_person()).get("/staff/").content.decode()
    assert "sidebar-help" not in body and "Help" not in body
