# Who else is off, on the leave request itself: design

30 December 2026. Status: approved and built 30 December 2026. A small change to one page and one pop-up.

## Why

Managers approving leave open the rota first to see whether others in the team are off, then
come back to decide. They asked for that to be shown on the request.

The Decide pop-up already lists teammates with approved leave on those days, but it is easy to
miss: it sits below the costs and balance, says nothing when nobody is off, and leaves out
people whose requests are still waiting.

**Goal:** a manager can see who else is off, and decide, without leaving Waiting for approval.

**Not goals:** blocking or limiting approval (the requirements rule out a maximum number off,
`07`); changing the staff request screen (REQ-02); changing the emails; warning about staffing
rules.

## Approaches

1. **Show it on the request (chosen).** A flag on each row, and the team's week in the pop-up.
   Answers the question before a click. The larger change.
2. **A View period button to the rota.** Small, but the manager still leaves the page, spots the
   clash and comes back. Its link is included in the chosen approach.

## The list: a new "Also off" column

After **What**, for each leave request:

| Case | Shown |
|---|---|
| Someone is off or has asked | An amber flag, "1 off, 1 also asking", then each name with the dates that overlap: "Dan Whitlock off Wed 17 – Fri 19 Feb" |
| Nobody | "Nobody else off" |
| The person has no team | "No team to check" |
| A cancellation request | A dash: approving it brings the person back |

More than three names show the first three and "and 2 more"; the pop-up has them all.

## The pop-up

In this order: who and when; the flag with every name; **the team's week**; the link **Open on
the rota**; then the costs, balance, note and buttons as now. This replaces the "Also off in …"
list. A cancellation request shows the week and link without the flag.

**The team's week** is a read-only table: the person asking first and highlighted, then the team
in rota order; a column per day. Each cell has the shifts, GP sessions and leave the rota would
show. Approved leave is filled in its type's colour; a request is outlined and says "requested",
so colour is never the only sign.

- It shows whole weeks, Monday to Friday. Saturday and Sunday appear only if the request covers
  them or someone in the team has something there.
- A request spanning more than two weeks shows its first two, and says the rest is on the rota.
  The names above it always cover the whole request.
- The pop-up is wider than the others, and the table scrolls sideways on a phone.

**Open on the rota** opens a new tab, so the request is not lost, at the request's first week,
for as many weeks as it spans (the rota's limit is 20), filtered to the team.

## Rules

- **The same team** means `Person.team`, so all of Reception together. The managers have been
  asked whether AG and PMC should be checked apart. That is not built here: the site is only on
  individual shifts, through their department.
- **Who is compared:** people in that team shown on the rota and employed during the request.
- **Off** is approved leave of any type, sickness and training included, and leave whose
  cancellation is not yet decided. **Asking** is a request still waiting.
- Overlap is by date. A part day counts and says which part: "Thu 18 Feb (morning)".
- The flag gives names and dates, never the type or description. The week shows only what the
  rota already shows that manager.

## Building it

- A new `leave/services/team_off.py` answers both questions: the clashes for a list of bookings,
  and the week for one. The list's clashes are fetched together, so the number of queries does
  not grow with the number of requests.
- The week does not use `shifts.services.window.payload`: that applies the viewer's own rota
  options ("only my shifts", "hide people with no shifts"), which would hide teammates here. It
  reuses `leave.services.serialize.leave_for`, so what a manager may see stays one rule.
- `leave/views/approve.py` and its two templates change, with styles in `components.css`. No
  model change, migration or new setting.
- "Approving" in `docs/admin/leave.md` is updated.

**Tests:** approved, waiting, cancellation-requested, declined and cancelled leave; another team;
no team; someone hidden from the rota or who has left; the edges of the dates; part days;
nobody off; more than three names; weekends; a request over two weeks; the rota link; a team
manager's view; the viewer's rota options having no effect; and the query count.
