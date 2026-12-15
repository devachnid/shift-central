import { hm, rowHours } from "./hours";
import { inkOn, leaveLabel } from "./leave";
import type { Appearance, EntryJson, LeaveJson, Options, Row, SessionJson } from "./types";

const dash = (s: string) => s.replace("-", "–");

/** The only inline style the grid uses: a tile's colours, which managers
 *  choose per item or per department. */
export function tileStyle(e: EntryJson, options: Options): Record<string, string> {
  const a: Appearance = e.appearance || {};
  const style: Record<string, string> = {};
  if (a.bg) style.background = a.bg;
  else if (e.kind === "shift" && options.department_colours && e.department_colour) style.background = e.department_colour;
  if (a.fg) style.color = a.fg;
  return style;
}

export function Tile({ entry, options }: { entry: EntryJson; options: Options }) {
  const a = entry.appearance || {};
  const cls = ["tile", `tile-${entry.kind}`, a.bold && "is-bold", a.italic && "is-italic", a.underline && "is-underline",
               a.strike && "is-strike", a.wrap && "is-wrap", a.size && `is-${a.size}`, entry.overtime && "is-overtime"]
    .filter(Boolean).join(" ");
  if (entry.kind === "separator") return <hr class="tile-separator" />;
  // The tile clips long text; the title carries the whole line for hover.
  if (entry.kind === "comment") return <div class={cls} style={tileStyle(entry, options)} title={entry.line || entry.text}>{entry.text}</div>;
  return (
    <div class={cls} style={tileStyle(entry, options)} title={entry.line}>
      <div>{dash(`${entry.start}-${entry.finish}`)}</div>
      {entry.break_minutes ? <div>{entry.break_minutes === 60 ? "1 hour break" : `${entry.break_minutes} min break`}</div> : null}
      {entry.department_name || entry.text ? <div>{[entry.department_name, entry.text].filter(Boolean).join(" · ")}</div> : null}
      {entry.wfh || entry.overtime ? <div class="tile-marks">{[entry.wfh && "WFH", entry.overtime === "paid" && "OT paid", entry.overtime === "toil" && "TOIL"].filter(Boolean).join(" · ")}</div> : null}
    </div>
  );
}

export function SessionTile({ session }: { session: SessionJson }) {
  return <div class="tile tile-session" title="From the GP rota app">{[session.part, session.label, session.site].filter(Boolean).join(" · ")}</div>;
}

/** Approved leave is a filled tile in the leave type's colour, its text white
 *  or ink for contrast; a pending request is an outline with a thick left
 *  edge in the colour and ink text, so it reads as not yet decided. */
export function LeaveTile({ leave }: { leave: LeaveJson }) {
  const cls = ["tile", "tile-leave", leave.status === "pending" && "is-pending"].filter(Boolean).join(" ");
  const style = leave.status === "pending" ? { borderColor: leave.colour, borderLeft: `3px solid ${leave.colour}`, color: "var(--ink)" }
    : { background: leave.colour, color: inkOn(leave.colour) };
  const title = [leaveLabel(leave), leave.paid === false ? "unpaid" : "", leave.paid === true ? "paid" : ""].filter(Boolean).join(" · ");
  return <div class={cls} style={style} title={title}>{leaveLabel(leave)}</div>;
}

/** Two shifts in one cell that overlap in time. */
export function overlaps(entries: EntryJson[]): boolean {
  const shifts = entries.filter((e) => e.kind === "shift" && e.start && e.finish);
  for (let i = 0; i < shifts.length; i++) for (let j = i + 1; j < shifts.length; j++) {
    if (shifts[i].start! < shifts[j].finish! && shifts[j].start! < shifts[i].finish!) return true;
  }
  return false;
}

const HOURS_WORD = { over: "over contracted hours", under: "under contracted hours", mixed: "over in one week, under in another" } as const;
const HOURS_MARK = { over: "⚠ ↑", under: "⚠ ↓", mixed: "⚠ ↕" } as const;

/** Under the name, for a row the viewer schedules: what the weeks shown hold
 *  (shifts and approved time off) against the contracted hours, and a warning
 *  when a week is over or under. The tooltip has each week. */
export function RowHoursLine({ row }: { row: Row }) {
  const h = rowHours(row);
  if (!h || (h.contracted === null && !h.scheduled && !h.overtime)) return null;
  return (
    <div class={`rota-hours${h.state ? " is-out" : ""}`} title={h.title}>
      {hm(h.scheduled)}{h.contracted !== null ? ` / ${hm(h.contracted)}` : ""}
      {h.overtime ? <span class="rota-hours-ot"> +{hm(h.overtime)} OT</span> : null}
      {h.state ? <span class="rota-hours-warn" role="img" aria-label={HOURS_WORD[h.state]}> {HOURS_MARK[h.state]}</span> : null}
    </div>
  );
}

/** In a day's column header: a warning with the number of staffing rules the
 *  day falls short of. The rules are its tooltip, and a click lists them
 *  under the header for anyone not using a mouse pointer. */
export function DayAlerts({ said, open, onToggle }: { said: string[] | undefined; open: boolean; onToggle: () => void }) {
  if (!said || !said.length) return null;
  const label = `${said.length} staffing ${said.length === 1 ? "rule" : "rules"} not met`;
  return (
    <span class="rota-alert">
      <button type="button" class="rota-alert-mark" title={said.join("\n")} aria-label={label} aria-expanded={open}
              onMouseDown={(e) => e.stopPropagation()} onClick={(e) => { e.stopPropagation(); onToggle(); }}>⚠ {said.length}</button>
      {open ? <ul class="rota-alert-list" role="status" onClick={(e) => e.stopPropagation()}>{said.map((s) => <li key={s}>{s}</li>)}</ul> : null}
    </span>
  );
}
