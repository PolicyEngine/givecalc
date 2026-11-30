import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen, within } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import TaxInfo from "../TaxInfo";
import { STATES } from "../../lib/api";
import { PROGRAM_LINKS } from "../../lib/programLinks";
import { STATE_PROGRAMS } from "../../lib/taxPrograms";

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
      links.map((link) => ({
        label: link.textContent,
        href: link.getAttribute("href"),
      })),
    ).toEqual(PROGRAM_LINKS[code] ?? []);
  });

  it("links only states the picker offers, over https", () => {
    const codes = STATES.states.map(({ code }) => code);
    for (const [code, links] of Object.entries(PROGRAM_LINKS)) {
      expect(codes).toContain(code);
      expect(links.length).toBeGreaterThan(0);
      for (const { href } of links) expect(href).toMatch(/^https:\/\//);
    }
  });

  it("no longer lists every state's policies", () => {
    renderCard("CA");
    expect(screen.queryByRole("button")).toBeNull();
    expect(screen.queryByText(/Vermont|Minnesota/)).toBeNull();
  });
});
