# 04 — Contracts and working patterns

**PAT-01** — Each non-GP person has **contracted weekly hours** and **days worked per week** on their profile, typed in by a manager. (amended November 2026: see LEAVE-01 and D-34)
*Why:* only the weekly total is fixed; days and hours are set by the rota. Days per week is needed for the leave placeholder (PAT-05).

**PAT-02** — There is **no fixed weekly pattern**. Which days someone works and how long each day is comes from **the rota**. *(Amended December 2026: a pattern kept in Practice HR is read as the default cost of a day of leave; see PAT-09. The rota still decides who works when.)*
*Why:* the practice decides days week to week. **Differs from the Practice HR design**, which uses a dated weekly pattern with AM/PM amounts.

**PAT-03** — Each person has **one contract** with one weekly total.
*Why:* nobody has overlapping contracts.

**PAT-04** — GPs work in sessions; **each session counts as 4 h 10 min** for leave and hours, with no exceptions (e.g. 6 sessions = 25 h a week).

**PAT-05** — **Average day** = weekly hours ÷ days worked per week (e.g. 30 h over 5 days = 6 h). It is used only as a **placeholder** for leave booked on a day the rota has not yet been set (see LEAVE-06). *(Amended December 2026: only for someone with no working pattern in Practice HR; see PAT-09.)*

**PAT-06** — A change of hours is entered as a **new contract in Practice HR from its date**; AMG Shift Central works out the new allowances from that date. Where allowances are typed, the manager adds the hours change as before. The leave effect is in LEAVE-12. *(Amended November 2026.)*

**PAT-07** — **Practice HR is the master for contracts, weekly hours or sessions, and leave terms. AMG Shift Central is the master for days per week, allowances, leave and balances.** Practice HR's built-in leave design is not used. *(Amended November 2026.)*
*Why:* a contract is entered once, where it is kept; the practice manager's written answers of November 2026.

**PAT-08** — Staff can work at **either site**; the site is shown by the department tag on each shift (e.g. Reception AG / Reception PMC).

**PAT-09** — AMG Shift Central **reads each person's working pattern from Practice HR** (the dated versions of their week, a morning and an afternoon figure for each day worked) and uses the version in force on a day as the **default cost of a day of leave**. *(Added December 2026.)*
- **A GP's day of leave costs the pattern's sessions** for that weekday at 4 h 10 min each (PAT-04), whatever the GP rota holds. A GP with no pattern costs the sessions the GP rota has published, as before.
- **Someone on hours** still costs their shifts on the rota (LEAVE-05). While the rota for the week is not set, the day costs the pattern's hours for that weekday in place of the average day, and is flagged to check in the same way (LEAVE-06).
- A half day costs the pattern's own morning or afternoon. A weekday the pattern leaves out costs nothing.
- A pattern is never edited here, and a change to one does not re-cost leave already booked.

*Why:* leave is booked long before a rota exists and the person must see their allowance when they book; a GP's rota is then built around the leave, so it never shows the sessions the leave cost. The practice manager's instruction of December 2026: Shift Central is where GP leave is costed, and the GP rota only shows it.

## Not needed, on purpose

- Fixed or dated weekly working patterns that decide who works when. (amended December 2026: Practice HR's patterns are read for the cost of leave only; see PAT-09)
- Alternating-week, rotating or seasonal patterns as contract types (worked example 17 not applicable).
- Annualised hours, term-time, zero-hours, bank or irregular-hours contracts (worked example 18 not applicable).
- Overlapping contracts, secondments, acting-up (worked example 9 not applicable).
- Backdated hours changes.
- Different session lengths for different GPs or session types.
- Staff working for more than one employer.
- Automatic syncing of contract details with Practice HR. (amended November 2026: contracts are read from Practice HR; see PAT-06 and PAT-07)
