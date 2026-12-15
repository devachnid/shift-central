import type { Row } from "./types";

/** A GP session, in minutes (4 h 10 min), as the hours report counts it. */
export const SESSION_MINUTES = 250;

export interface WeekHours {
  week: string;                // the Monday, ISO
  shifts: number;              // minutes: shifts that are not overtime, and GP sessions
  leave: number;               // minutes: approved time off, at what it cost
  overtime: number;            // minutes: shifts marked overtime, kept out of the comparison
  contracted: number | null;   // minutes, or null when there is no figure to compare with
}

export interface RowHours {
  weeks: WeekHours[];
  scheduled: number;           // shifts + leave over the weeks shown
  contracted: number | null;   // over the weeks that have a figure; null when none has
  overtime: number;
  state: "" | "over" | "under" | "mixed";
  title: string;               // one line a week, for the tooltip
}

function addDays(iso: string, n: number): string {
  const d = new Date(`${iso}T00:00:00Z`);
  d.setUTCDate(d.getUTCDate() + n);
  return d.toISOString().slice(0, 10);
}

/** 450 → "7h 30m", 2250 → "37h 30m", 480 → "8h", 0 → "0h". */
export function hm(minutes: number): string {
  const m = Math.round(Math.abs(minutes));
  const h = Math.floor(m / 60), rest = m % 60;
  return rest ? `${h}h ${rest}m` : `${h}h`;
}

function weekDay(iso: string): string {
  return new Date(`${iso}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });
}

/** What the row's weeks hold against what the person is contracted for.
 *  null when the server sent no figures (a row the viewer does not schedule). */
export function rowHours(r: Row): RowHours | null {
  if (!r.contracted) return null;
  const weeks: WeekHours[] = Object.keys(r.contracted).sort().map((week) => {
    const w: WeekHours = { week, shifts: 0, leave: 0, overtime: 0, contracted: r.contracted![week] };
    for (let i = 0; i < 7; i++) {
      const day = addDays(week, i);
      for (const e of r.cells[day] ?? []) {
        if (e.kind !== "shift") continue;
        if (e.overtime) w.overtime += e.hours; else w.shifts += e.hours;
      }
      w.shifts += (r.sessions[day] ?? []).length * SESSION_MINUTES;
      const l = r.leave?.[day];
      if (l && l.status === "approved" && l.cost) w.leave += l.cost / 60;
    }
    return w;
  });
  const compared = weeks.filter((w) => w.contracted !== null);
  const over = compared.some((w) => Math.round(w.shifts + w.leave) > w.contracted!);
  const under = compared.some((w) => Math.round(w.shifts + w.leave) < w.contracted!);
  const lines = weeks.map((w) => {
    const total = w.shifts + w.leave;
    const parts = [`${weeks.length > 1 ? `Week of ${weekDay(w.week)}: ` : ""}${hm(total)} scheduled`];
    if (w.leave) parts[0] += ` (${hm(w.leave)} of it time off)`;
    if (w.contracted !== null) {
      const gap = Math.round(total) - w.contracted;
      parts.push(`${hm(w.contracted)} contracted`);
      parts.push(gap > 0 ? `over by ${hm(gap)}` : gap < 0 ? `under by ${hm(gap)}` : "matches");
    }
    if (w.overtime) parts.push(`plus ${hm(w.overtime)} overtime`);
    return parts.join(", ");
  });
  return {
    weeks,
    scheduled: weeks.reduce((n, w) => n + w.shifts + w.leave, 0),
    contracted: compared.length ? compared.reduce((n, w) => n + w.contracted!, 0) : null,
    overtime: weeks.reduce((n, w) => n + w.overtime, 0),
    state: over && under ? "mixed" : over ? "over" : under ? "under" : "",
    title: lines.join("\n"),
  };
}
