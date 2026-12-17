import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import TaxInfo from "../TaxInfo";
import { STATES } from "../../lib/api";
import { PROGRAM_LINKS } from "../../lib/programLinks";
import { STATE_PROGRAMS } from "../../lib/taxPrograms";

/** Every link the card should show, written out apart from PROGRAM_LINKS. */
const EXPECTED_LINKS: Record<string, [string, string][]> = {
  AZ: [
    [
      "Arizona's charitable tax credits: caps and certified organizations",
      "https://azdor.gov/tax-credits/credits-contributions-qcos-and-qfcos",
    ],
  ],
  MS: [
    [
      "Mississippi's charitable tax credits: caps, certified organizations and how to apply",
      "https://www.dor.ms.gov/forms-resources/incentives-credits/charitable-credits/qco-qfcco",
    ],
  ],
  NH: [
    [
      "New Hampshire's education tax credit: cap, approved organizations and how to apply",
      "https://www.revenue.nh.gov/taxes-glance/tax-credit-programs/nh-education-tax-credit-program",
    ],
    [
      "New Hampshire's education tax credit law (RSA 77-G)",
      "https://gc.nh.gov/rsa/html/V/77-G/77-G-mrg.htm",
    ],
  ],
  WA: [
    [
      "Washington's capital gains tax amounts by year",
      "https://dor.wa.gov/taxes-rates/other-taxes/capital-gains-tax/do-you-owe-capital-gains-tax",
    ],
    [
      "Washington's charitable deduction law (RCW 82.87.080)",
      "https://app.leg.wa.gov/rcw/default.aspx?cite=82.87.080",
    ],
  ],
};

function renderCard(stateCode: string) {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <TaxInfo stateCode={stateCode} />
    </QueryClientProvider>,
  );
}

describe("TaxInfo", () => {
  it.each(STATES.states)("shows $name's program and its links", ({ code }) => {
    renderCard(code);
    expect(screen.getByText(STATE_PROGRAMS[code].title)).toBeTruthy();
    expect(screen.getByText(STATE_PROGRAMS[code].description)).toBeTruthy();
    const program = screen.queryByRole("list");
    const links = program ? within(program).getAllByRole("link") : [];
    expect(
      links.map((link) => [link.textContent, link.getAttribute("href")]),
    ).toEqual(EXPECTED_LINKS[code] ?? []);
  });

  it("links only states the picker offers", () => {
    const codes = STATES.states.map(({ code }) => code);
    for (const code of Object.keys(PROGRAM_LINKS)) {
      expect(codes).toContain(code);
    }
  });

  it("no longer lists every state's policies", () => {
    renderCard("CA");
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByText(/Vermont|Minnesota/)).toBeNull();
  });
});
