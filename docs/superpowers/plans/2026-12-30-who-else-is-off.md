# Who else is off: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** show who else in the team is off on each leave request, in Waiting for approval and in the Decide pop-up.

**Architecture:** one new read-only service, `leave/services/team_off.py`, used by `leave/views/approve.py`. Server-rendered; no model change and no JavaScript.

**Tech stack:** Django templates, pytest.

**Spec:** `docs/superpowers/specs/2026-12-30-who-else-is-off-design.md`

## Global constraints

- Copy: "1 off, 1 also asking", "Nobody else off", "No team to check", "and 2 more", "Open on the rota".
- The flag carries names and dates only, never a type or description.
- The list's clashes cost the same number of queries however many requests there are.

## Review focus

- One person with two bookings in the request's dates counts once.
- Someone with approved leave and a request in the same dates counts as off, not as both.
- Dates outside the request are clipped off what the flag says.
- A request that crosses a month or year end reads correctly.
- A request from a person who is hidden from the rota still shows their own row.

### Task 1: the service

**Files:** create `leave/services/team_off.py`; test `tests/test_team_off.py`.

**Produces:**
- `clashes(bookings) -> {booking pk: Clashes}`, with an entry for each request whose person has a team. `Clashes` has `lines` (a sentence per person), `flag`, `first` (three lines) and `more` (how many are left).
- `week(booking, user) -> dict | None`: `days`, `rows` (`person`, `asking`, `cells`), `cut` (true when weeks were left off). None with no team.
- `rota_url(booking) -> str`.

- [x] Write the tests the spec lists for clashes, the week and the link; see them fail.
- [x] Write the service; see them pass; commit.

### Task 2: the page and the pop-up

**Files:** `leave/views/approve.py`, `templates/leave/approve.html`, `templates/leave/decide_dialog.html`, `templates/leave/_team_week.html`, `templates/ui/_dialog.html` (a class block), `static/css/components.css`, `docs/admin/leave.md`; test `tests/test_team_off.py`.

- [x] Write the view tests: the column's four cases, the pop-up's order, a cancellation request with a week and no flag, and the query count; see them fail.
- [x] Change the views, templates, styles and guide; see them pass.
- [x] Look at both screens in a browser, desktop and phone. Run `ruff check .` and all of `pytest`; commit.
