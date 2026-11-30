import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { load } from "js-yaml";
import { describe, expect, it } from "vitest";
import { getTaxProgramsData, STATE_PROGRAMS } from "../taxPrograms";

const config = load(
  readFileSync(resolve(__dirname, "../../../../config.yaml"), "utf8"),
) as { federal_info: unknown; state_programs: unknown };

describe("tax program descriptions", () => {
  it("matches the API config for every state", () => {
    expect(STATE_PROGRAMS).toStrictEqual(config.state_programs);
  });

  it("matches the API config for federal information", () => {
    expect(getTaxProgramsData("DC").federal).toStrictEqual(config.federal_info);
  });
});
