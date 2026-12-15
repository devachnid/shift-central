import { describe, expect, it } from "vitest";
import { hm, rowHours } from "./hours";
import type { EntryJson, LeaveJson, Row } from "./types";

const shift = (hours: number, extra: Partial<EntryJson> = {}): EntryJson => ({
  id: 1, kind: "shift", start: "09:00", finish: "17:00", break_minutes: 0, department: null, department_name: "",
  department_colour: null, text: "", overtime: "", wfh: false, appearance: {}, hours, line: "", ...extra,
});
const leave = (cost: number | null, status: "approved" | "pending" = "approved"): LeaveJson =>
  ({ id: 1, type: "Annual leave", colour: "#fff", part: "whole", label: "Annual leave", status, cost });
const row = (extra: Partial<Row>): Row => ({
  person: 1, name: "A", colour: "", job_title: "", team: "", is_gp: false, editable: true,
  cells: {}, sessions: {}, leave: {}, contracted: { "2026-12-14": 2250 }, ...extra,
});

describe("hm", () => {
  it("writes hours and minutes", () => {
    expect([hm(450), hm(2250), hm(480), hm(0)]).toEqual(["7h 30m", "37h 30m", "8h", "0h"]);
  });
});

describe("rowHours", () => {
  it("draws nothing for a row the server sent no figures for", () => {
    expect(rowHours(row({ contracted: null }))).toBeNull();
  });

  it("matches when the week's shifts add up to the contract", () => {
    const days = ["2026-12-14", "2026-12-15", "2026-12-16", "2026-12-17", "2026-12-18"];
    const h = rowHours(row({ cells: Object.fromEntries(days.map((d) => [d, [shift(450)]])) }))!;
    expect([h.scheduled, h.contracted, h.state]).toEqual([2250, 2250, ""]);
    expect(h.title).toBe("37h 30m scheduled, 37h 30m contracted, matches");
  });

  it("counts approved time off at its cost, and not a request still waiting", () => {
    const h = rowHours(row({
      cells: { "2026-12-14": [shift(450)] },
      leave: { "2026-12-15": leave(27000), "2026-12-16": leave(null, "pending"), "2026-12-17": leave(27000, "pending") },
    }))!;
    expect([h.scheduled, h.state]).toEqual([900, "under"]);
    expect(h.title).toBe("15h scheduled (7h 30m of it time off), 37h 30m contracted, under by 22h 30m");
  });

  it("keeps overtime out of the comparison and leaves comments out altogether", () => {
    const h = rowHours(row({
      contracted: { "2026-12-14": 480 },
      cells: { "2026-12-14": [shift(480), shift(120, { overtime: "paid" }), shift(0, { kind: "comment" })] },
    }))!;
    expect([h.scheduled, h.overtime, h.state]).toEqual([480, 120, ""]);
    expect(h.title).toContain("plus 2h overtime");
  });

  it("is over when the shifts pass the contract", () => {
    const h = rowHours(row({ contracted: { "2026-12-14": 480 }, cells: { "2026-12-20": [shift(600)] } }))!;
    expect(h.state).toBe("over");
    expect(h.title).toContain("over by 2h");
  });

  it("totals the weeks shown and flags any week that is out, naming each", () => {
    const h = rowHours(row({
      contracted: { "2026-12-14": 480, "2026-12-21": 480 },
      cells: { "2026-12-14": [shift(600)], "2026-12-21": [shift(360)] },
    }))!;
    expect([h.scheduled, h.contracted, h.state]).toEqual([960, 960, "mixed"]);
    expect(h.title.split("\n")).toEqual([
      "Week of 14 Dec: 10h scheduled, 8h contracted, over by 2h",
      "Week of 21 Dec: 6h scheduled, 8h contracted, under by 2h",
    ]);
  });

  it("makes no comparison where there is no contracted figure", () => {
    const h = rowHours(row({ contracted: { "2026-12-14": null }, cells: { "2026-12-14": [shift(300)] }, sessions: { "2026-12-15": [{ part: "AM", label: "", site: "" }] } }))!;
    expect([h.scheduled, h.contracted, h.state]).toEqual([550, null, ""]);
    expect(h.title).toBe("9h 10m scheduled");
  });
});
