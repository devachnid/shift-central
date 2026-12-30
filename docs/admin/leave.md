# Leave

**Where:** sidebar › Time off (`/time-off/`), with Requests (the list), My leave, Year
planner and, for managers, Waiting for approval, Bank holidays and Blackouts under it. Reports › Leave.
Settings › Leave types and Leave settings (managers). A person's statement is on their
profile, Pay & time off tab. Staff › Allowances (`/staff/allowances/`, managers) lists the
allowance figures to check. Everyone uses Time off; the approving, booking and
settings are for managers. Messages, the notice board and phone notifications are built: see
[Engagement](engagement.md).

## The mental model

**Everything is in hours and minutes, for everyone.** Allowances, costs and balances
are shown as "7 h 30 min", never as days, so a part-time nurse and a full-time receptionist
are counted the same way. A day off costs what the person was due to work that day. A
GP's day costs the sessions of their working pattern at 4 h 10 min each.

**The rota decides what a day costs, and the working pattern fills in before there is
one.** Book a Holiday on a day on which someone is rostered 08:00 to 16:15 with a lunch
break and it costs those worked hours. A day with no shift costs nothing. Where the week
has no rota yet, the day costs the hours of that weekday on the person's working pattern,
read from Practice HR. A GP's day always costs their pattern's sessions. Nobody types a
figure unless the rota or the pattern is wrong or missing.
See [what a day costs](#what-a-day-costs).

**Balances are worked out every time, never typed.** What a person has left is their
pro-rated allowance plus any adjustments, less the days approved, and the
[statement](#the-statement-and-how-to-read-it) lists every line of that sum. So a
leaving date arriving from Practice HR, a changed rota or a corrected allowance changes the
answer everywhere without anything being re-posted.

**An approved booking covers the grid; it does not delete it.** The person's shifts for
those days leave the grid, the hours report and the notify emails, and come back if the
leave is cancelled. A booking by the hour shortens the shift it falls in and puts the
original times back on cancelling.

**Nobody decides their own leave.** Another manager approves a manager's request. The
one exception is a flag the practice manager's own profile can carry,
[Own leave needs no approval](access.md#the-permissions-link), which another all-teams
manager ticks for them: nobody can tick it on themselves.

**Every change is written down.** Booking, approving, declining, cancelling, editing,
overriding a cost, adjusting a balance, changing hours and every edit on the bank
holiday, blackout, leave type and leave settings pages writes a line in the
[Activity log](access.md#the-two-logs), with who, when and the figures before and
after. A person's History link (managers) shows their booking and adjustment lines beside
their field changes.

**Leave can be booked in a person's current leave year and the next**, and no further. A
leave year is a person's own: it starts on the month and day on their profile, 1 January
for nearly everyone.

## Allowances and hours changes

**Where:** profile › Pay & time off, and Staff › Allowances. The fields are in [People](people.md#typed-here-the-pay--time-off-tab).
Each person has two full-year allowances in **hours** for each of the two leave years: annual
leave and bank holiday. Where the person's contract in Practice HR carries leave terms they are
[worked out from the contract](#allowances-worked-out-from-the-contract) and a manager checks
them; where it does not, a manager types them.

**The year's figure is pro-rated by the weeks the person is employed in it.** The rules
a manager needs, all worked out for them:

- The weeks are counted from the person's start date, or the year's start if they were
  already here, to their finish date, or the year's end. **A part week counts as a whole
  week, and a year is 52 weeks, never 53**: 365 days is 52 weeks and a day, and the odd
  day (the split first and last weeks) is not a week of its own. Someone here all year
  shows "52 weeks of 52".
- The share is the full-year figure divided by 52, times the weeks.
- The total is rounded **once**, to the nearest half hour (a quarter of an hour rounds up), and
  never exceeds the full-year figure.
- **For a GP the one rounding is to the nearest whole session** (4 h 10 min; half a session
  rounds up), not the half hour, whether the full-year figure was worked out or typed. A
  salaried GP on 200 h a year who starts on 1 July gets 27/52 of it, 103 h 51 min, which is
  25 sessions: 104 h 10 min.
- Example: 225 h a year for someone who starts on 1 July. The year has 184 days left, so
  27 weeks, and 27/52 of 225 h is 116.83 h, shown as 117 h.
- The annual leave allowance and the bank holiday allowance are each worked out this way.
- A year with no allowance entered has none, and the statement says "not set". The person
  (unless a GP) is also on the Health card's *Needs hours and allowances* list.

**A change of hours part-way through a year**, for a person whose allowances are typed, is
entered with **Add hours change…**, under the statement on the Pay & time off tab (managers;
not for yourself). Where the leave year shown is worked out from the person's contract the
link is not there: the statement says "Hours changes come from Practice HR." instead, because
a new contract there starts a new allowance from its date by itself.

| Field | What it does |
|---|---|
| **From** | The first day of the new arrangement. It must be in the person's previous, current or next leave year ("Choose a day in the previous leave year, this one or the next"), so last year's contract can still be put right in January; after the year's first day (the first row is the profile's own allowances) and not the day of an earlier change. |
| **Weekly hours**, **Days per week** | The new contract. They become the person's hours on that day. |
| **New annual leave allowance**, **New bank holiday allowance** | The **full-year** figures for the new hours, in hours. The system works the year out week by week from both rows. |
| **Reason** | Required. It is recorded with the change. |

- The year's first allowance must already be entered; the dialog says so if not.
- **The two sides add up to the person's weeks in the year**, 52 for someone here all
  year. The week in which the change falls is counted once, at the old figure; the new
  figure has the weeks that are left. A change on 1 July 2026 is 26 weeks at the old
  figure and 26 at the new. (Until December 2026 that week was counted on both sides,
  which showed 53 weeks in a year.)
- A change dated today or earlier copies the new weekly hours and days onto the profile
  at once, unless a later change is already in force: a back-dated change is recorded and
  works out its own days, but it does not undo the later one. A change dated in the future
  is copied by the Practice HR sync (every fifteen minutes) once the day has come, so nobody
  has to remember to visit the profile. It is copied once: a manager's later edit to the
  profile is not overwritten by the next sync.
- If the change leaves the person's annual leave **below zero**, the managers are emailed,
  and the person is on the Health card's *Negative leave balances* list.
  Nothing is blocked.
- For a GP the new weekly hours are not copied onto the profile; their sessions, not hours,
  cost their leave, so the allowances are what the change is for.

**Changing when a person's leave year starts** (a profile field, `MM-DD`) is refused once
they have an allowance or a waiting or approved booking, because those are filed under the
years the old date made. Set it before anything else is entered.

## Allowances worked out from the contract

**Where:** Staff › Allowances (`/staff/allowances/`, managers); each person's profile › Pay &
time off; the four allowance boxes on the Health card. The contract and its leave terms are
entered in Practice HR, on the contract type or on the contract itself.

**The contract is typed once, in Practice HR, and Shift Central does the arithmetic.**
Practice HR holds each contract's weekly hours (or sessions, for a GP) and its annual leave
terms: days a year for staff on hours, weeks a year for GPs, with any steps for length of
service ("23 after 1 year"). At every read of Practice HR, every fifteen minutes, Shift Central
works out both full-year allowances for the person's current leave year and the next, and
keeps them in step when the contract changes. Next year's allowance therefore exists from the
first day of this year, so leave can be booked ahead at any time.

**A worked-out figure counts straight away, and waits for a manager to check it.** Staff can
book against it at once. It shows as "worked out, not yet checked" and stays on the
*Allowances to check* list until a manager presses **Confirm**. Nobody is emailed.

How the figures are worked out. Each line of this is shown beside the figure, as "23 days (1
complete year on 1 Jan 2027) × 37.5 h ÷ 5 = 172 h 30 min":

| | Staff on hours | GPs (sessions) |
|---|---|---|
| **Annual leave** | days × weekly hours ÷ 5 | weeks × sessions a week |
| **Bank holidays** | bank holidays in the leave year × weekly hours ÷ 5 | bank holidays in the year × 2 sessions × sessions a week ÷ the full-time week (8) |
| **Rounding** | each to the nearest half hour, a quarter hour rounding up | each to the nearest whole session, half a session rounding up; a session is 4 h 10 min |

- **Service** is complete years from the person's start date, and **a step up starts on
  the anniversary**, part-way through the leave year, not at the next 1 January. Someone
  who started on 1 June 2026 on "22 days, 23 after 1 year" completes a year on 1 June
  2027: Shift Central adds an allowance from that day at the 23-day figure, exactly as it
  does for a change of hours, and the year is shared between the two by weeks. Full time
  that is 22 weeks at 165 h and 30 weeks at 172 h 30 min: 169 h 30 min for 2027, and the
  full 172 h 30 min from 2028. The working beside the new figure says "23 days (1 complete
  year on 1 Jun 2027)". (Until December 2026 a step waited for the next leave year.)
- **An allowance added for a step follows the checking setting** like the year's first
  figure: the contract is the same, so the days per week carry on and there is nothing
  extra for a manager to look at. One added for a change of contract always waits.
- **The bank holidays counted are the ones on the [Bank holidays](#bank-holidays) list** for
  that leave year, so an extra bank holiday added there is included at the next read. A year
  with none on the list gives a bank holiday allowance of nothing; the Health card says so
  (*Bank holidays not entered*).
- Two contracts in force together are each worked out and rounded, then added.
- These are **full-year** figures. A starter, a leaver and a change part-way through the year
  are pro-rated from them exactly as [above](#allowances-and-hours-changes).

**What changes a figure, and what never does:**

| What happens in Practice HR | What Shift Central does |
|---|---|
| Nothing: the person completes a year of service that reaches a step | Adds a new allowance from the anniversary at the step's figure, with the same weekly hours and days per week. |
| A new contract, or a change of weekly hours or sessions | Adds a new allowance from the contract's start date, with the new weekly hours. This is what **Add hours change…** does by hand. The days per week are copied from the ones in force; if the new contract changes them, correct them in the box beside **Confirm**, or at any time afterwards with **Change…**. An allowance from a date part-way through the year always waits for a manager, even with *Count as checked straight away*: the contract does not say how many days a week the person works, so someone must look. |
| The leave terms change | Every figure in the two leave years is worked out again. A figure that comes out different goes back to "not yet checked"; one that comes out the same keeps its check. |
| A contract's date is corrected | The allowance moves to the corrected date. |
| A bank holiday is added or removed here | The bank holiday allowance is worked out again at the next read and goes back to "not yet checked". |

- **A figure a manager typed is never overwritten.** If it is what the contract gives, it
  becomes "worked out" and follows the contract from then on. The boxes take two decimal
  places, so a GP's figure typed as 66.67 is the contract's 16 sessions (66.6667 h): it is
  taken over at the exact figure. If it differs it is kept, and
  listed under *Allowances that differ from the contract* with both figures until a manager
  either presses **Use the worked-out figure** or leaves it as it is.
- **A leave year that has ended is never rewritten.** If a contract is changed with a date
  inside last year, the person is listed, for a manager to put the difference right with an
  [adjustment](#adjustments).
- **Nothing booked is ever cancelled** because a figure went down. The person appears on the
  Health card's *Negative leave balances* list like anyone else below zero, a GP included.
- **A worked-out figure whose contract no longer gives one** (the terms removed, the contract
  ended or gone from Practice HR) is left as it is, with its check, in case the feed is wrong
  for a while. The person is listed under *Contracts to look at in Practice HR* ("the 2027
  allowance was worked out, but the contracts no longer give a figure (no contract from
  Practice HR)"). Put the contract right, or take the figure over: **Change…** with the same
  figures and a reason makes it typed.

**Who is not worked out.** A year is left as typed, and the profile says nothing about a
working, when the person has no contract in Practice HR yet; when their contract has no leave
terms (set to "Not worked out" there, or a type with none: **GP trainees**, whose allowance
NWSSP tells the practice); when the contract has no fixed weekly hours (bank staff); or when
the person moves between hours and sessions inside the year. For these people a manager types
the figures as before, and adds any hours change by hand. One thing is done for them: once
this year has figures and next year has none, next year starts with a copy of this year's,
marked "copied from last year, not yet checked". If the person's contract later gains terms,
a copied figure that is what the contract gives simply becomes "worked out" (checked or not,
as it was), and one that is not is replaced by the worked-out figure.

**The Allowances page** has a Team box and four lists, each also a box on the Health card:

| List | Who is on it | What to do |
|---|---|---|
| **Allowances to check** | Every worked-out or copied figure nobody has checked. Also "hours changed on 1 June; add the hours change" for a typed person whose contract changed in the year. | Read the working. **Confirm** if it is right; **Change…** to type your own figures with a reason (the row becomes typed), or, on an allowance from a later date, to correct only its days per week (the figures stay worked out); **Add hours change…** for the second kind. **Confirm all shown** confirms every row listed that you can act on, as filtered by the Team box; your own rows are not confirmed. |
| **Allowances that differ from the contract** | Typed figures that are not what the contract gives, with both shown; a typed hours change on a day the contracts do not change; a finished year whose figures the contracts no longer give. | **Use the worked-out figure**, or **Remove this change**, or leave it: a typed figure is a manager's decision. For a finished year, an adjustment. |
| **Bank holidays not entered** | A leave year being worked out with no bank holiday on the list. Empty until Practice HR has sent its first contract; it stays on once a figure has been worked out, even if the contracts later go. | Add them under Time off › Bank holidays. |
| **Contracts to look at in Practice HR** | Someone with no contract in force today, or none from a day in the year ("no contract from 1 July 2027"), or whose steps do not rise, or whose worked-out figure the contracts no longer give. Empty until Practice HR has sent its first contract; it stays on once a figure has been worked out. | Put the contract right in Practice HR. Until then the earlier figures carry on. |

- A team manager sees their own team. **Nobody confirms or changes their own figures**: a
  manager's own rows are listed without buttons, for another manager. The Health card counts
  only the rows you can act on, so your own waiting figure shows on the page but not in the
  count.
- **Confirm all shown** sends each row with the figures the page showed. A row whose figure
  changed in the meantime (a read of Practice HR happened), that was confirmed already, that
  is not yours to confirm, or that came with days per week outside 1 to 7 is not confirmed,
  and the page says "1 not confirmed: changed since this page was drawn, already confirmed,
  not yours to confirm, or days per week not from 1 to 7", so nothing is confirmed unseen.
- **Change…** is not offered on a figure of a leave year that has ended, and a change of
  its figures is refused: put it right with an [adjustment](#adjustments). Its days per week
  and its **Confirm** still work.
- The same state, working and buttons are beside each figure on the person's
  [Pay & time off tab](people.md#typed-here-the-pay--time-off-tab). Staff see their figures as
  before, with no state and no working.
- Every figure written, confirmed, changed or removed is in the Activity log and the person's
  History. The app's own writes are by `practice-hr`, with the working as the reason.

Three things worth knowing:

- **A figure typed over the contract's stays listed** under *Allowances that differ from the
  contract* for as long as it differs. There is no way to mark it as meant; the list is the
  reminder.
- **A typed first figure does not carry past the next contract change.** The figures from the
  new contract's date are worked out and listed for checking, and can be changed there with
  **Change…**.
- **With *Count as checked straight away*** a figure can change after a contract change with
  only the History entry to show it, except a change part-way through a year, which always
  waits for a manager.

**Once the first year has been checked**, an all-teams manager can turn the checking off:
Settings › Leave settings › **Allowances worked out from a contract** › *Count as checked
straight away*. Figures made or changed after that no longer wait, except an allowance from a
date part-way through a year, which always waits because its days per week need a person to
look; ones already waiting still do; typed figures that differ are listed either way.

## What a day costs

Each day of a booking is costed when the booking is made (a request is costed when it is
approved), and shown in the dialog before you save.

| Booking | The cost of a day | Shown as |
|---|---|---|
| Whole day, the week has a rota | The shifts on the rota that day, after breaks. Overtime-marked shifts do not count. A day with no shift costs 0 | the rota, or "no shift" |
| Whole day, the **whole week** has no rota, and the person has a working pattern | The pattern's hours for that weekday, morning and afternoon together. A weekday the pattern leaves out costs 0 | "working pattern — no rota yet", flagged; or "not worked on the working pattern", not flagged |
| Whole day, the **whole week** has no rota, and no working pattern | The person's **average day**: weekly hours divided by days per week | "average day — no rota yet", flagged |
| Morning or afternoon | Half of the rota's or the average day's figure. On the working pattern, the pattern's own morning or afternoon | |
| Times (a start and a finish) | Finish less start | |
| A GP with a working pattern, whole day | The pattern's sessions for that weekday at 4 h 10 min each, whatever the GP rota holds. A morning or an afternoon costs the pattern's own | "working pattern", not flagged |
| A GP with no working pattern, whole day | Their sessions published on the GP rota that day at 4 h 10 min each, plus any shift typed into their cell; neither, no cost | |

**The working pattern.** Practice HR keeps each person's working week as dated versions:
a morning and an afternoon figure for each day worked, in hours, or in sessions for a GP.
Shift Central [reads them](sync.md#what-one-sync-does) with the people, every fifteen minutes, and uses the
version in force on the day, so a change of days from a date is honoured for leave after
it. The profile's **Pay & time off** tab shows the pattern in force today, for example
"Tue 8 h 20 min, Wed 8 h 20 min, Thu 8 h 20 min, Fri 8 h 20 min: 33 h 20 min a week", or
says that Practice HR holds none. To set or change one, see Practice HR's guide
(People › Employments › **Add a working pattern**); it cannot be edited here. **A changed
pattern re-costs no leave already booked**: edit the booking, or type the figure, if a
booked day should change.

**The week rule.** A day counts as "rota not set" only when the person's whole Monday to
Sunday week has nothing on it: no entry of any kind (a comment counts as one) and no session. A blank Wednesday in a week that has shifts is
a day off, and costs nothing. The average day comes from the allowance row in force that
day (so a change of hours is honoured), else from the profile; with neither, the cost is 0
and the dialog says the weekly hours are not set.

**Costs to check.** A day someone on hours has costed on the working pattern or the average day is a placeholder. A **whole day** is
**re-costed from the rota when a manager sets the shift behind the leave**: right-click the
day on the grid and choose **Shift behind the leave…**, enter the shift the person would have
worked and save it. The shift stays hidden under the leave, the day's cost becomes that
shift's hours, and the managers are emailed ("Leave cost to check for [Name]"). They are
emailed even when the shift confirms the same figure the average day gave, so they know
the day is settled. Writing the person's other days does not change it. Until it is set, the Health
card's *Leave costs to check* lists the days, each linking to its booking.

The other way to settle a placeholder is to type the figure into the booking's **Allowance
used** box (Edit), and it is the only way for a **half day**, whose placeholder the shift
behind it never clears. A day a manager has typed a figure for is never re-costed, and the
shift dialog on a half-day, timed or typed-figure booking changes no cost. On a timed booking
the grid menu offers **Edit the day's shift…** instead, and the dialog edits the shift the
leave sits in, opening on the times they would have worked (see [Booking leave](#booking-leave-managers)).

**Which allowance a day draws on.** The leave type decides: Holiday takes annual leave,
TOIL takes the TOIL balance, Bank holiday takes the bank holiday allowance, and the others
(Sick leave, Training, Maternity and so on) take **nothing**: they record the hours for
the record and, later, the payroll report, but touch no balance. **A Holiday day that is a
listed bank holiday** takes the bank holiday allowance instead of annual leave, whatever
the rota says (the bank holidays page, [below](#bank-holidays)).

**Overriding a day.** In the Add or Edit time off dialog, each day has its own
**Allowance used** box, showing the computed figure in grey. Type a different one and that
day is fixed at it, marked "set by a manager", with the note "set when booked" or "set when
edited" unless you wrote Manager notes when booking. It is the way to put right a day the rota
got wrong, or to give a bank holiday its hours. The Activity log keeps the old and new figure.

- **Typing hours.** Every hours box (these, Adjust and Add for everyone) takes `7:30`
  (hours and minutes) or decimal hours (`7.5`, `7.5h`, `7`). Anything else (`7h30`, `7,5`,
  `1e3`) is refused: Adjust and Add for everyone say "Type hours as 7:30 or 7.5", and a
  day's box in the dialog says "Could not read the hours for" that date. A day cannot be more
  than 24 hours ("A day has 24 hours: check the hours for" that date).
- **Edit opens with the costs.** Each day's box shows a figure a manager typed before (as
  `7:30`) and shows the computed cost in grey for the other days, with the balance before and
  after. A waiting request's Edit shows its costs but no boxes ("Costs can be set once the
  request is approved"), since its days do not exist until it is approved. Add has no boxes
  when the staff member is yourself: your own leave is costed from the rota.
- **The person can read the notes.** The person sees, in the booking's View dialog and on My
  leave, the Manager notes and the note beside a figure you typed ("set by a manager: …"), and
  on their statement the reason for every adjustment. Write them for the person to read; a
  private comment about someone belongs on their Notes tab, which they cannot open.

## The Time off list

**Where:** Time off › Requests (`/time-off/`). Approved and waiting bookings, newest first, for the
current leave year and the next to begin with: a member of staff's own, or everyone's for a manager.

| Column | What it shows |
|---|---|
| **Staff**, **First day off**, **Last day off**, **Days** | Who, the dates, and the calendar days in the booking (weekends included). |
| **Type**, **Display** | The type's name, and the coloured label as the grid shows it. |
| **Pay**, **Allowance used** | Paid or unpaid, and the hours the days took. |
| **Status** | Waiting for approval, Approved or Cancellation requested. |

**What each person sees.** **Staff see only their own time off here**, never a colleague's. Managers see
everyone on the rota: their own people in full, and other teams' people by type only, without the
description, pay or cost. Filters above the table: **From**, **To**, **Type**, **Status** and, for managers,
**Team**. Declined and cancelled bookings are left out unless you choose them under Status, and then only
your own and your people's show; so with Cancellation requested. A manager sees another team's cancellation
request as Approved, and their **Approved** filter includes it.

Staff can still see who is off, by type only, on the rota and the [year planner](#the-year-planner-and-the-leave-report), for the people the
rota shows them. The View dialog they open from the rota shows a colleague's dates, type and status, never the
description, pay, cost or who decided. A declined or cancelled booking, or one of someone the rota hides from
them, is not found. Managers get **Download**, the same rows
as the screen as CSV, and **Edit** and **Cancel** links on their people's rows. Staff get **Request time
off +**; managers **Add time off +**.

## Requesting leave (staff)

**Where:** Time off › My leave, or the **Request time off +** button on the Time off page
(`/time-off/request/`). A page rather than a pop-up, so it works on a phone.

The page opens with the person's balance (annual leave remaining, how much is available
to request once other requests are counted, and TOIL). Then:

1. Choose the **type**. Only the types a manager has marked requestable are offered
   (Holiday, TOIL, Training, Compassionate, Authorised absence and Unpaid leave to begin with).
   Sickness, family leave and the rest are recorded by a manager.
2. Optionally overtype **Display**, the label shown on the grid for this booking only.
3. Choose the first and last day, **Days to include** (whole days, morning, afternoon or
   times; the last three are one day only) and write a note for the manager.
4. The page shows each day's cost and the balance before and after (one line for each
   leave year, when the request runs over the end of one). **Send request** appears when the
   request passes its checks.

A request is refused when: the dates are outside this leave year and the next; any day is in
a [blackout](#blackouts) for the person's team; it overlaps leave they already have, waiting or
approved; or its cost is more than they have **available**. **Send request** is not offered, and
where the reason shows depends on the check: a red message at the top of the page for the
dates, for an overlap (it names the booking already there) and for a blackout ("Leave cannot be
requested on one of these days (a blackout period)": it does not name the day); and, for too little
available, the balance line reads "more than the … available" in red and the page says so where the
button would be.

**What "available" is checked against.** Annual leave and bank holidays are one pool: a bank
holiday inside the request takes from the same figure as the annual leave around it, so the two are
added together and compared once. A request that runs over the end of the person's leave year is
checked year by year, each part against that year's available figure (a year with no allowance has
none). TOIL is checked against the TOIL available, whatever the year. A manager asking for their
own leave through Add time off gets the same checks, and the refusal appears at the top of the
dialog: "This would take 37 h 30 min of annual leave (bank holidays included) and 25 h is available"
(the year is named when the request touches two: "… in 2027 and 0 min is available").

Sending emails the managers who can manage the person. A waiting request is shown on the
rota grid hatched, with the type and "requested", so colleagues can see who has asked; it
covers no shifts and costs nothing until it is approved. Everyone else sees the type only,
never the description, the pay or the cost.

**My leave** (`/time-off/mine/`) lists the person's own time off, with the statement above
it, and **Request cancellation** against approved leave whose last day is today or later.
Past leave is cancelled by a manager. A person cannot withdraw a *waiting* request
themselves; a manager can decline or cancel it.

## Booking leave (managers)

A manager records leave directly, without a request: **Add time off +** on the Time off
page, **Rota › Time off…** in the sidebar, or right-click a cell on the [rota](rota.md#time-off-on-the-grid)
and choose **Time off…** (the person and day are filled in).

The dialog is the staff page's with a **Staff member** (the people you manage) and the
costs editable: **Type of time off**, **Display**, **First day off**, **Last day off**, **Days to include**, the
per-day **Allowance used** table (not for your own leave) with its total and the balance before and after, and under
**Advanced** a **Paid or unpaid** box and **Manager notes**. The paid box shows for every
type but counts only for a type where the manager chooses; for the others it is ignored.
It redraws as you change a field, once the staff member, type and both dates are in, and leaves the box you are in alone:
a date can be typed straight through (day, month, year) and the costs follow when you pause. The button is **Add time off**.

- The booking is **approved at once**, the shifts are covered, and the person is told by
  [Notify staff](rota.md#notify-staff) like any other rota change. They are not sent a
  separate email.
- A manager's booking has **no blackout check and no balance check**: it can take someone
  below zero (the Health card then lists them). It still refuses a booking that overlaps
  their other leave, or falls outside this leave year and the next.
- Every type can be booked, including Sick leave, Maternity and KIT days.
- **A timed booking** (say 14:00 to 15:30) shortens the shift it falls inside: at the start
  of the shift the shift begins later, at the end it finishes earlier, in the middle it
  finishes where the leave starts (the rest of that day leaves the grid; add a second shift
  if both halves should show). If the day has no shift containing the time, the booking
  is kept and costs its hours with nothing to shorten. A shift set on that day afterwards is
  cut around the leave in the same way, and one that is exactly the leave's times is hidden
  under it. To change the day's shift, right-click the leave and choose **Edit the day's
  shift…**: the dialog opens on the shift the person would have worked, leave included (09:00
  to 17:00, not the 09:00 to 14:00 the grid shows), with a note giving the leave's times. It
  finds the shift the leave shortened, or the one it hides when the leave is the whole of it,
  or the day's only shift; with none it says **Add shift**. Saving cuts the shift around the
  leave again: change the start to 08:00 and 08:00 to 14:00 shows, with 08:00 to 17:00
  remembered for when the leave is cancelled. The shift must include the leave: one that
  leaves it out is refused ("The shift must include the leave, 14:00–15:30"). On a day with
  more than one shift, the others can only be changed once the leave is cancelled.
- **Booking your own leave** when you do not have *Own leave needs no approval*: the dialog
  says it will wait for another manager, and sends it as a request (so the staff rules,
  blackouts and balance included, apply to it, and only requestable types can be used).

## Approving

**Where:** Time off › Waiting for approval (`/time-off/approve/`), and the Health card's
*Requests waiting* box (which counts the requests of the people you manage, not your own).

The list is oldest first, for the people you manage: who, team, what and when, who else is
off, how long it has waited, the cost and the person's note. Requests and **cancellation requests** (shown
as "asked to cancel") are both here. **Decide** opens the request: who else in
the team is off, the team's week, its days with their costs, the balance before and after,
and a note box.

**Also off** names the others in the same team who are off on any of those days, or have asked
to be: "1 off, 1 also asking". Any type of approved time off counts, sickness and training
included, but only names and dates are given. A part day counts and says which part. It is
there to inform you: nothing stops you approving. A cancellation request has a dash, because
approving it brings the person back.

**The team's week** in the pop-up shows the team's shifts and time off for the weeks the request
touches, two at most. **Open on the rota** opens all of them on the rota in a new tab, so the
request stays where it is.

Then:

- **Approve** applies the booking (covers shifts, writes the costs) and emails the person.
  It checks again that nothing else has been booked over the same days meanwhile. It does
  not check the balance: you saw it in the dialog, and a manager can approve into the red.
- **Decline** records your note and emails the person. A declined request keeps no days.
- For a cancellation request, **Approve cancellation** undoes the leave and **Refuse
  cancellation** leaves it as it was. Approving undoes the **whole** booking, days already
  taken included. If part of it has been taken, refuse the request and Edit the booking to end
  on the last day taken (see below), and say so in the note, which the person is emailed.

The note you write goes into the email to the person, so write it for them to read.

**The reminder.** A request that has waited this many working days or more, the number on
[Leave settings](#emails-and-the-reminder), reminds the managers, once. A cancellation request
is reminded in its own right, even if the request it cancels was. Working days are Monday to
Friday less bank holidays.

## Cancelling, editing

**Cancelling.** A manager cancels any approved or waiting booking, **past days included**:
the Time off list's **Cancel** link, or **Cancel time off** on the rota menu. The shifts come back, the
costs go, and the person is emailed. Cancelling always undoes the **whole** booking. To end a
booking early, keeping the days already taken and giving back the rest, **Edit** it and move its
**Last day off** back instead; that works on a booking begun last leave year too (29 December to
5 January, cut short in January). For a person's own request, see above.

**Editing.** **Edit**, on the list or in the booking's View dialog, changes the type, the
dates, the part, the display text and the paid flag of an approved or waiting booking.
Changing the dates, part or type is done by undoing the leave and applying it again
inside one transaction, so the costs are worked out afresh; any figure a manager typed
for a day that is still in the booking is kept, and a figure you type now becomes an
override. Changing only the display text or paid flag re-costs nothing. Only the days an edit **adds** are held to
this leave year and the next: an edit that keeps the booking's days (the display text, the paid
flag, a typed figure or the type), or that moves the first day later or the last day earlier, can be
made to a booking from an earlier leave year, while moving the first day earlier or the last day later
into a year outside the two is refused ("Leave can be booked in this leave year and the next"). The
overlap check is as for a new booking.
When the type
changes, the paid flag is worked out again as for a new booking (the type's own setting, or your
choice where the type allows one; **—** means the type's default). A booking of a type that has
since been archived can still be edited, and its type stays on offer for it. Manager notes are not
editable in the dialog. Staff cannot edit: they cancel and request again.

## Adjustments

**Where:** the statement on the profile's Pay & time off tab, **Adjust…**.

An adjustment adds or takes away hours from a balance, and carries the reason, who and when.

| Field | What it does |
|---|---|
| **Leave year** | The year's first day: the person's previous, current or next leave year (the current one to begin with). Last year's is there so its statement can be put right in January; leave itself is still booked in this year and the next only. |
| **Account** | Annual leave, Bank holiday allowance or TOIL. |
| **Hours** | `15:00` or `7.5` adds; a minus sign (`-4:00`) takes away. At most 2000 hours either way. |
| **Reason** | Required. |

It shows on the statement as a line and in the Activity log. **The person reads the reason** on
their own statement, so write it for them.

**2026 carry-over** (migration, MIG-04): in January 2027 the managers type each person's
carry-over from FindMyShift as an adjustment to annual leave in the 2027 year, with the reason
"carried over from FindMyShift 2026". Nothing is imported from FindMyShift; the figures
are typed from its balances. TOIL is a running balance that never resets, and TOIL
adjustments belong to the person rather than to a year.

## Bank holidays

**Where:** Time off › Bank holidays (`/time-off/bank-holidays/`, managers).

The list for a year, with the days seeded for England and Wales for 2026 and 2027. **The
practice adds a day by hand, such as a one-off, with the form below the list** (day and name),
and **Delete** takes one off. Nothing is added automatically: a year that is not listed
has none. Add next year's before 1 January, because next year's bank holiday allowance is
worked out from this list from that day; until then it is 0 and the Health card says *Bank
holidays not entered*.

Three things depend on the list: a Holiday day that falls on a listed day draws on the bank
holiday allowance, working-day counting skips them (the reminder), and the
[worked-out bank holiday allowance](#allowances-worked-out-from-the-contract) counts them.
Adding or deleting a day changes that figure at the next read, and it goes back to "not yet
checked".

**Booking one for everyone.** Each row has **Add for everyone**, which lists the people you
manage:

- Each has a tick box and their hours, the suggestion being the shift they most often
  worked on that weekday in the four weeks before the bank holiday (the largest on a tie; 0 if
  none). Change any figure (typed as described under [overriding a day](#what-a-day-costs); not
  over 24 hours) and untick anyone it does not apply to.
- **GPs are listed at 0 and unticked**: the practice is closed but their sessions are the
  GP rota app's.
- **Add bank holiday for everyone ticked** books a whole-day Bank holiday for each, with
  the typed hours as the cost. Anyone already booked that day is skipped and counted, as is
  anyone whose leave year does not yet allow it.
- You are not on the list: a manager's own bank holiday is booked by another manager.

The bank holiday allowance the person has left, positive or negative, **moves into annual leave**: the
statement shows "Bank holiday allowance less bank holidays taken (moves into annual leave)", and
annual leave remaining includes it. So working a bank holiday gives that time back as
leave, and a bank holiday allowance that is smaller than the bank holidays taken takes the
difference out of annual leave.

## Blackouts

**Where:** Time off › Blackouts (`/time-off/blackouts/`, managers).

A blackout is a range of days staff **cannot request** leave for, for chosen teams or for
everyone (no team ticked). Add one with **Add blackout +**: first day, last day, the teams and a
note. A request touching a blacked-out day is refused with "Leave cannot be requested on one of
these days (a blackout period)", which does not say which day. **Managers can still
book** it. A blackout does not affect leave already approved. Blackouts, bank holidays, leave
types and Leave settings are the practice's, not a team's: a team manager can black out any team
or everyone and add or delete a bank holiday, and it holds for the whole practice.

## Leave types

**Where:** Settings › Leave types (`/settings/leave-types/`, managers).

Fifteen types are there from the start, in the order the requirements list them. You edit
what a type is called, its colour (the tile and the planner), its place in the lists, whether
staff can request it, and whether the manager chooses paid or unpaid; you can archive it, or
**add your own**.

| Column | Meaning |
|---|---|
| **Takes its days from** | Annual leave, the bank holiday allowance, TOIL or nothing. It decides the arithmetic. |
| **Staff can request** | Whether it appears on the request page. |
| **Paid or unpaid** | "Manager chooses", or fixed paid, or unpaid. |
| **On the payroll report** | Always, if unpaid, for leavers, or never: for the payroll report that comes in a later release. |

- What a type **takes its days from**, and how it reaches payroll, are **fixed on the fifteen
  standard types** and, on one you add, can be chosen once and are then locked as soon as it
  has any booking. This is so that no edit changes the arithmetic of leave already booked.
- **Renaming is safe**: the system finds the bank holiday and unpaid types by what they are, not
  their names.
- **Archive** instead of deleting. An archived type is not offered, but its bookings stand,
  and the bank holiday type has to be in use for "Add for everyone" to work.
- The type's **name** is the label on the tile, and it is what the GP rota app is sent for a GP's leave
  (see [GPs](#gps)). A custom type's name therefore reaches that app.

## The statement and how to read it

**Where:** the profile's Pay & time off tab for managers; the same figures in My leave for
the person. A **Leave year** box switches between the person's previous, current and next years
(last year's, which an adjustment can still put right, as well as the two leave is booked in). The summary is
at the top: annual leave allowance (pro-rated), bank holiday allowance, adjustments, what is
taken, the bank holiday balance, **annual leave remaining** (bold), what is available to request,
and TOIL. **How it is worked out** under it lists every line, in order:

| Line | What it is |
|---|---|
| Annual leave allowance and Bank holiday allowance, one line per allowance row | The dates, "27 weeks of 52 at 225.00 h", and the share. If the figure was rounded or capped, a further line says "rounded to the half hour" ("rounded to the whole session" for a GP) or "…and capped at the full-year figure". "not set" when none. |
| An adjustment | Its reason and account, with the hours. The person sees the reason. |
| A booking day | "Mon 8 Mar: Holiday (annual, rota)", its cost taken off. The account is annual or bank holiday, and the source after the comma says where the figure came from: rota, working pattern, average day, half day, times, set by a manager or no shift. |
| *Requested: …* | A waiting request and its cost. **Not taken off** the remaining figure, but off *available*. |
| Bank holiday allowance less bank holidays taken | Positive: a credit that adds to annual leave. Negative: a deficit that comes off it. |
| **Annual leave remaining, bank holidays included** | Allowance + adjustments − days taken + the line above. |
| Annual leave available to request | Remaining less the requests waiting. What a staff request is tested against. |
| TOIL adjustment / TOIL day / *Requested* | TOIL's own lines, of **every year** (it never resets). |
| TOIL earned, TOIL remaining, TOIL available | Hours of shifts marked **TOIL** in the rota, up to **today** (a TOIL shift hidden under leave is not counted), plus adjustments, less TOIL taken; available is less any waiting. |

**Leave that draws on no allowance.** Sick leave, Training and the other types that take their
days from nothing are not lines of the sum above. A second table under it, headed *Leave that
draws on no allowance*, lists them for the record ("Tue 2 Mar: Sick leave", "Requested: Training
3 Mar") with their hours. They are in no figure.

**Sick pay.** Where the person's contract in Practice HR carries a sick pay scheme, the statement
also has a *Sick pay* block: **Full pay left** and **Half pay left** in working days, each out of what the scheme
gives and with the days used, the rolling 12 months they are counted over, and a line for any days
after both ran out, on statutory sick pay only. It is no part of the leave sum; how it is worked
out is in [Absence](absence.md#sick-pay).

An approved TOIL booking dated in the future already reduces the remaining figure, as an
approved holiday does. Hours worked and marked TOIL for a day not yet reached do not count until
that day.

Remaining goes **negative** when a manager books or approves more than is left, or after an
hours change. That is allowed; it shows in red on the Health card, for GPs as for anyone else.

## The year planner and the leave report

**Year planner** (Time off › Year planner, `/time-off/planner/`). Everyone sees it. Months
are rows, days run across aligned by weekday (so a column is always the same weekday),
weekends are shaded and bank holidays tinted. Each approved booking is a coloured cell with the
person's initials, a hatched one is still waiting. Choose the year, a type and a team. Hover for
the name and the type. It shows the type only, never the reason.

**Leave report** (Reports › Leave, `/reports/leave/`). A table by team with a total for each,
for a range (the viewer's current leave year to begin with; **Refresh** applies a new one).
Managers see the people they manage and themselves; staff see only their own row. Managers can
choose one person in the **Person** box; **Download** then holds only their row.

| Column | Meaning |
|---|---|
| **Allowance** | Annual plus bank holiday, pro-rated. "not set" if none. |
| **Adjustments** | Annual and bank holiday adjustments for the year. |
| **Days** | The calendar days booked in the range, approved bookings only. |
| **Deducted** | The hours those days took from annual leave and the bank holiday allowance. |
| **Remaining** | Annual leave remaining, as on the statement, for the leave year the range starts in. |
| **TOIL** | TOIL remaining. |

**Download** gives the same as CSV. A range that crosses a New Year shows the first year's
remaining figure, so keep the range inside one leave year for the figures to mean anything.
The *Instances* and *Trigger* columns are sickness, described in [Absence and payroll](absence.md#recording-sickness).

## Emails and the reminder

Plain-text emails, sent through the same mail relay as Notify staff. If mail is not set up, nothing
is sent, each is recorded as "mail not configured" and every screen still works. A failed
send never stops a booking.

| When | To | Subject |
|---|---|---|
| A request or a cancellation request is made | Every manager who can manage the person, once each, never the person | "[Name] has requested time off" or "… has asked to cancel time off" |
| A request is approved or declined; a cancellation is approved or refused | The person | "Your time off has been approved", "…declined", "…cancelled" or "…kept" |
| A booking with average-day (placeholder) days is made; or a manager sets the shift behind a placeholder day (even at the same figure), or a rota write changes an approved whole day's cost | The managers | "Leave cost to check for [Name]" |
| An hours change added with **Add hours change** leaves annual leave below zero | The managers | "[Name]'s leave balance is negative" |
| A request (or a cancellation request) is still waiting after the number of working days set below | The managers, once per request | "Time off request still waiting" |

The managers emailed are those who can manage the person, have an active login, have started
and have not left; never the person. Subjects name the person and say what happened, never the reason or the note. A
decision email to the person carries the manager's note. Links in every email are full addresses.

The negative-balance email is sent for an hours change added here with **Add hours change**.
A change that arrives from Practice HR sends no email. It shows on the Health card's *Negative
leave balances* line, and its new allowance waits on Staff › Allowances under *Allowances to
check*.

**The reminder** is `deploy/manage leave_reminders`, started by
`shift-central-leave-reminders.timer` at 08:20 each weekday (a few minutes' random delay, and it
catches up after downtime). It prints how many reminders it sent. Settings › Leave settings
(`/settings/leave/`) holds two settings. **Remind the managers when a request has waited this
many working days** (3 to start; 1 to 30) is any manager's. **Allowances worked out from a
contract** (*Wait for a manager to check them*, to start, or *Count as checked straight away*)
is an all-teams manager's; other managers see it and cannot change it. See
[Allowances worked out from the contract](#allowances-worked-out-from-the-contract).

## GPs

GPs are booked, requested and approved exactly like anyone else, with these differences.

- **A GP's leave is costed from their working pattern in Practice HR**: the sessions of that weekday, 4 h 10 min
  each, whatever the GP rota holds. So a GP who works Tuesday to Friday, two sessions a day, and books Monday to
  Friday is shown 0 for the Monday and 8 h 20 min for each other day, when they ask and before any rota exists.
  The GP rota is built around approved leave, so it never shows the sessions the leave cost; it only shows the
  leave. If a day should cost something else (a swapped day, an extra session), type the figure in **Allowance
  used**.
- **A GP with no working pattern in Practice HR** costs the sessions published on the GP rota that day, plus any
  shift typed into their cell; a day with neither costs nothing, which is every day booked before the rota is
  published. Give every GP a working pattern. A GP never has an average day.
- **Leave does not remove a session from the grid.** The session is the rota app's. The leave tile shows above
  it, and the rota app flags the clash (see `docs/admin/shift-central.md` in that app's repository).
- **The GP rota app reads approved GP leave from here**, every fifteen minutes, so
  the GP rota shows who is off and assisted fill never assigns them. It replaces FindMyShift as that app's source. The
  [feed](sync.md#the-gp-rota-app-reads-gp-leave-from-here) carries only the email, dates, part and the type's
  name. Request or approve a GP's leave here, not in the rota app.
- A GP's email must match the one the rota app holds, or their leave is not shown there.
  That app's status page lists the addresses it could not match.
- A GP is on the Staff list with **no weekly hours**. A partner's or a salaried GP's
  allowances are [worked out from their contract](#allowances-worked-out-from-the-contract)
  in whole sessions (8 weeks at 6 sessions a week is 48 sessions, 200 h); a GP trainee's are
  typed, in the same way as for anyone else. A part-year figure for any GP is rounded to the
  whole session. A GP is never on the Health card's *Needs hours and allowances* list; a GP
  whose leave goes below zero is on *Negative leave balances* like anyone else. Their
  statement shows a full-year figure such as 266.6667 h as 266 h 40 min.

## Leave already approved in the old leave system

Leave approved in the old leave system for dates after go-live is brought in **once**, from that
system's CSV export, by a command on the server. It books each row as a manager's booking
(approved, audited, on the grid and the statement like one typed on the Time off page) and
sends no email. Copy the export to the server, then, as root:

    mv old-leave.csv /var/lib/shift-central/old-leave.csv
    chown shift-central:shift-central /var/lib/shift-central/old-leave.csv
    chmod 600 /var/lib/shift-central/old-leave.csv
    deploy/manage import_old_leave --file /var/lib/shift-central/old-leave.csv --as you@example.org --dry-run
    deploy/manage import_old_leave --file /var/lib/shift-central/old-leave.csv --as you@example.org
    rm /var/lib/shift-central/old-leave.csv

**The file must be in `/var/lib/shift-central`, owned by the `shift-central` user.**
`deploy/manage` runs the command as that user, which cannot look inside `/root` or anyone's
home folder whatever the file's own permissions: left there, the command stops with
"Permission denied" and says where to put it.

`--as` is the email of the all-teams manager the bookings are recorded as made by. **Run the
dry run first**: it prints exactly what the real run would, and keeps nothing. Delete the file
afterwards (the last line); it holds everyone's leave.

**Do it after** the people are on the Staff list with their hours and days per week (an average
day needs them), and the leave types and bank holidays have been looked over.

**What it prints.** Every row of the export, under one of these headings, with the old
system's id first:

| Heading | What it means |
|---|---|
| Booked | The leave is here, and its cost agrees with the old system (or it is a GP's, see below) |
| Booked, with a cost to check | The leave is here, and the hours it costs here differ from the old system's figure; both are shown. Open the booking and type the right figure in **Allowance used**, or leave it to be re-costed when the shift behind the leave is set ([What a day costs](#what-a-day-costs)) |
| Left for you to enter by hand | Not booked; the line says why. Add it on the Time off page |
| Already here from an earlier run | Booked by a run before this one, and left alone |

and a count of the rows deleted in the old system, which are never booked.

**What a day costs.**

- **A GP's days are fixed at the old system's sessions, 4 h 10 min each**, the same number on
  each day of the booking ("fixed at 2 sessions a day"), as a figure set by a manager. They are
  not costed from the GP rota: the sessions for a day months away may not be there yet, and a
  day with none would cost nothing. A fixed figure is never re-costed; change it with Edit.
- **Everyone else is costed here**, from the rota, or on their working pattern or an average day where the week has no
  rota yet (the line says how many days). The old system's hours are printed beside the figure
  when the two differ.
- A Holiday day that is a listed bank holiday takes the bank holiday allowance, as always.

**What is left for you.** A row that is not approved in the old system; one that needs an
average day for someone whose weekly hours or days per week are not set (it would be booked at
no cost, and typing the hours in later re-costs nothing: set them, then run the import again);
one that ended before
today (only leave still to come is imported, so an export of everything is safe to use); one whose start or end
has a time of day (it is not whole days); a GP's row whose sessions do not come to whole
sessions a day; a name that nobody here has, or that two people have; a leave type that is not
here (the old "Annual Leave" is Holiday; the others must have the same name here); leave that
overlaps a booking already here; the leave of the manager named by `--as`, which is their own;
and any row you name with `--skip`.

- **`--skip 4478`** leaves a row out, by its id in the export. Use it for a row the export
  cannot express, for example one booking that is part annual leave and part TOIL. Repeat it
  for more.
- **`--match "Old Name=work.email@example.org"`** says who a name in the export is, when the
  old system holds a different name from Practice HR. Repeat it for more.

**Running it again** books nothing twice: each booking carries "Old leave system no. 4127." at
the start of its Manager notes, followed by the old comment, and a row whose number is already
here is left alone, even if the booking has since been cancelled. (Keep the number if you edit
the Manager notes. Without it a second run still cannot book the leave twice, because leave
that overlaps is refused, but the row is listed under "Left for you to enter by hand".) So the
export can be taken again on the day the old system is switched off, to pick up what was
approved meanwhile.
A row deleted or changed in the old system after it was imported is **not** followed: cancel or
edit that booking on the Time off page.

**Afterwards.** The person can read the Manager notes, so they see the old comment. The days
are on the grid, and are in the next **Notify staff** like any other rota change. The Health
card's *Leave costs to check* lists the days costed on an average day, and *Negative leave
balances* anyone the imported leave takes below zero (the import, like any manager's booking,
has no balance check).

## What is not here yet

Left for later releases, so do not look for them. Sickness (instances, triggers, long
sickness, the past schedule and converting holiday to sickness), the leaver, return and
year-end flags, the payroll report and the one-page summaries are built: see
[Absence and payroll](absence.md).

- Repeating time off, a limit on how many can be off at once, notice periods, a second level of
  approval, delegating approval and automatic approval.
- Importing balances, or bookings from FindMyShift. Balances are typed in as adjustments, as above; only the old
  leave system's approved future leave is imported ([above](#leave-already-approved-in-the-old-leave-system)).

The Django admin (`/admin/leave/`) shows the bookings, days, adjustments, blackouts, leave types,
bank holidays and the setting, **read-only**: nothing can be added, changed or deleted there, and a
booking is cancelled on the Time off pages, never deleted. Leave types and the setting are
edited under Settings, bank holidays and blackouts under Time off. It is for looking, not for
booking.
