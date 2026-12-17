import { describe, expect, it } from "vitest";
import { STATES } from "../api";
import { STATE_PROGRAMS, getTaxProgramsData } from "../taxPrograms";

// tests/test_tax_programs.py compares the text of these programs with the API.
describe("getTaxProgramsData", () => {
  it.each(STATES.states)("shows $name's own program", ({ code }) => {
    const { federal, state } = getTaxProgramsData(code);
    expect(federal.title).toBe("Federal Charitable Deduction");
    expect(federal.description).not.toBe("");
    expect(state).toEqual(STATE_PROGRAMS[code]);
    expect(state).toBeTruthy();
  });

  it("covers the states the picker offers and no others", () => {
    expect(Object.keys(STATE_PROGRAMS).sort()).toEqual(
      STATES.states.map(({ code }) => code).sort(),
    );
  });
});
