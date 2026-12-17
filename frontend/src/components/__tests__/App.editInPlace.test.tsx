/**
 * Changing an answer in the review after a calculation recalculates in
 * place: no Edit, Continue or Calculate clicks, and the URL follows the new
 * result.
 */

import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import {
  render,
  screen,
  cleanup,
  fireEvent,
  waitFor,
  act,
} from "@testing-library/react";
import type { SavingsRequest, SavingsResponse } from "../../lib/types";

// Recharts' ResponsiveContainer needs ResizeObserver, which jsdom lacks.
globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
} as unknown as typeof ResizeObserver;

// The headline and the bunching check come from /api/savings.
const calls: {
  request: SavingsRequest;
  resolve: (r: SavingsResponse) => void;
  reject: (error: Error) => void;
}[] = [];
// The curve follows the headline; it stays loading unless a test settles it.
const curves: SavingsRequest[] = [];
const curveCalls: { resolve: (r: unknown) => void; reject: (error: Error) => void }[] = [];

vi.mock("../../lib/api", async (importOriginal) => {
  const actual = (await importOriginal()) as Record<string, unknown>;
  return {
    ...actual,
    calculateSavings: vi.fn(
      (request: SavingsRequest) =>
        new Promise<SavingsResponse>((resolve, reject) => {
          calls.push({ request, resolve, reject });
        }),
    ),
    calculateDonation: vi.fn((request: SavingsRequest) => {
      curves.push(request);
      return new Promise((resolve, reject) => {
        curveCalls.push({ resolve, reject });
      });
    }),
  };
});

/** Headline requests, leaving out the bunching checks. */
const main = () => calls.filter((call) => !call.request.bunching);

async function resolve(index: number, savings: number) {
  const call = main()[index];
  await act(async () => {
    call.resolve({
      year: call.request.year,
      donation_amount: call.request.donation_amount,
      baseline_net_tax: 0,
      net_tax_at_donation: -savings,
      tax_savings: savings,
      baseline_net_income: 0,
      net_income_after_donation: 0,
      bunching: null,
    });
  });
}

const stateOf = (request: SavingsRequest) =>
  (
    request.household.households?.household.state_name as
      | Record<string, string>
      | undefined
  )?.[String(request.year)];
const wagesOf = (request: SavingsRequest) =>
  request.household.people["adult-1"]?.employment_income?.[String(request.year)];

/** Waits past the in-place recalculation delay. */
async function settle() {
  const { EDIT_IN_PLACE_DELAY_MS } = await import("../../App");
  await act(() => new Promise((r) => setTimeout(r, EDIT_IN_PLACE_DELAY_MS + 100)));
}

const TEXAS = "/?amount=1000&income=75000&state=TX&year=2026";
const MARRIED = "/?amount=1000&income=75000&state=TX&married=1&spouse_age=38&spouse_income=20000&year=2026";

/** Opens a Texan giving $1,000 on $75,000 and shows its result. */
async function openTexas(link = TEXAS) {
  window.history.replaceState(null, "", link);
  const App = (await import("../../App")).default;
  render(<App />);
  await waitFor(() => expect(main().length).toBe(1));
  await resolve(0, 0);
  await waitFor(() =>
    expect(screen.getByText("Your $1,000 gift costs you $1,000 in 2026.")).toBeInTheDocument(),
  );
}

const location = () => screen.getByRole("combobox", { name: "Where you live" });
const calculate = () => screen.getByRole("button", { name: "Calculate tax impact" });
const BANNER = /The calculation didn.t finish/;
const CALCULATING = "Calculating...";
const LOADING = "Loading the chart across donation amounts...";
const FAILED = "The chart could not load. Calculate again to retry.";
/** Waits a moment, far short of the in-place recalculation delay, so a
 * request seen by then was asked for at once. */
const soon = () => act(() => new Promise((r) => setTimeout(r, 50)));

/** The curve for a headline of `savings` on the request's gift. */
function curveFor(request: SavingsRequest, savings: number) {
  return {
    year: request.year,
    donation_amount: request.donation_amount,
    baseline_net_tax: 0,
    net_tax_at_donation: -savings,
    tax_savings: savings,
    marginal_savings_rate: 0.05,
    baseline_net_income: 0,
    net_income_after_donation: 0,
    curve: [{ donation: 0, net_tax: 0, marginal_savings: 0.05, net_income: 0 }],
  };
}

describe("changing an answer in the review", () => {
  beforeEach(() => {
    calls.length = 0;
    curves.length = 0;
    curveCalls.length = 0;
    vi.resetModules();
  });

  afterEach(() => {
    cleanup();
    window.history.replaceState(null, "", "/");
  });

  it("recalculates a new state and points the URL at it", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MA" } });
    await waitFor(() => expect(main().length).toBe(2));
    expect(stateOf(main()[1].request)).toBe("MA");
    expect(main()[1].request.donation_amount).toBe(1_000);
    expect(window.location.search).toContain("state=TX");

    await resolve(1, 50);
    await waitFor(() =>
      expect(screen.getByText("Your $1,000 gift costs you $950 in 2026.")).toBeInTheDocument(),
    );
    expect(window.location.search).toContain("state=MA");
    expect(window.location.search).not.toContain("state=TX");
    // Still on the review: no step was walked through.
    expect(screen.getByRole("heading", { name: "Review and calculate" })).toBeInTheDocument();
  });

  it("asks once for a burst of state changes", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MA" } });
    fireEvent.change(location(), { target: { value: "ME" } });
    fireEvent.change(location(), { target: { value: "NH" } });
    await settle();
    expect(main().length).toBe(2);
    expect(stateOf(main()[1].request)).toBe("NH");
  });

  it("recalculates a gift once on Enter, and not again on leaving the field", async () => {
    await openTexas();
    const gift = screen.getByRole("spinbutton", { name: "Gift" });
    fireEvent.change(gift, { target: { value: "2000" } });
    await settle();
    expect(main().length).toBe(1);
    fireEvent.keyDown(gift, { key: "Enter" });
    await soon();
    expect(main().length).toBe(2);
    expect(main()[1].request.donation_amount).toBe(2_000);
    fireEvent.blur(gift);
    await settle();
    expect(main().length).toBe(2);
    await resolve(1, 0);
    await waitFor(() => expect(window.location.search).toContain("amount=2000"));
  });

  it("recalculates new wages when the field is left", async () => {
    await openTexas();
    const wages = screen.getByLabelText("Wages and salaries, not counting tips");
    fireEvent.change(wages, { target: { value: "90000" } });
    fireEvent.blur(wages);
    await waitFor(() => expect(main().length).toBe(2));
    expect(wagesOf(main()[1].request)).toBe(90_000);
    await resolve(1, 0);
    await waitFor(() => expect(window.location.search).toContain("income=90000"));
  });

  it("waits for a new spouse's age before recalculating as married", async () => {
    await openTexas();
    fireEvent.change(screen.getByRole("combobox", { name: "Marital status" }), {
      target: { value: "married" },
    });
    await settle();
    expect(main().length).toBe(1);
    const age = screen.getByLabelText("Your spouse's age");
    fireEvent.change(age, { target: { value: "38" } });
    fireEvent.blur(age);
    await waitFor(() => expect(main().length).toBe(2));
    expect(Object.keys(main()[1].request.household.people)).toHaveLength(2);
    await resolve(1, 0);
    await waitFor(() => expect(window.location.search).toContain("married=1"));
    expect(window.location.search).toContain("spouse_age=38");
  });

  it("waits for a Maryland county before recalculating", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MD" } });
    await settle();
    expect(main().length).toBe(1);
    fireEvent.change(screen.getByLabelText("County"), {
      target: { value: "MONTGOMERY_COUNTY_MD" },
    });
    await waitFor(() => expect(main().length).toBe(2));
    expect(stateOf(main()[1].request)).toBe("MD");
  });

  it("does not calculate before the first Calculate", async () => {
    // No income in the link, so the form opens on the income step.
    window.history.replaceState(null, "", "/?amount=1000&state=TX&year=2026");
    const App = (await import("../../App")).default;
    render(<App />);
    fireEvent.change(screen.getByLabelText("Wages and salaries, not counting tips"), {
      target: { value: "75000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(screen.getByRole("heading", { name: "Review and calculate" })).toBeInTheDocument();

    fireEvent.change(location(), { target: { value: "MA" } });
    await settle();
    expect(calls.length).toBe(0);

    fireEvent.click(screen.getByRole("button", { name: "Calculate tax impact" }));
    await waitFor(() => expect(main().length).toBe(1));
    expect(stateOf(main()[0].request)).toBe("MA");
  });

  it("never shows a superseded result under the new answers", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MA" } });
    await waitFor(() => expect(main().length).toBe(2));
    fireEvent.change(location(), { target: { value: "NY" } });
    await waitFor(() => expect(main().length).toBe(3));

    await resolve(2, 70); // New York, on screen
    await waitFor(() =>
      expect(screen.getByText("Your $1,000 gift costs you $930 in 2026.")).toBeInTheDocument(),
    );
    await resolve(1, 50); // Massachusetts, superseded, arriving late
    expect(screen.getByText("Your $1,000 gift costs you $930 in 2026.")).toBeInTheDocument();
    expect(
      screen.queryByText("Your $1,000 gift costs you $950 in 2026."),
    ).not.toBeInTheDocument();
    expect(window.location.search).toContain("state=NY");
  });

  it("asks for no curve for an answer already passed over", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MA" } });
    await waitFor(() => expect(main().length).toBe(2));
    fireEvent.change(location(), { target: { value: "NY" } });
    await waitFor(() => expect(main().length).toBe(3));
    await resolve(1, 50); // Massachusetts, superseded
    await resolve(2, 70);
    await waitFor(() => expect(curves.map(stateOf)).toEqual(["TX", "NY"]));
  });

  it("asks for a passed-over answer's curve when the review comes back to it", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MA" } });
    await waitFor(() => expect(main().length).toBe(2));
    fireEvent.change(location(), { target: { value: "NY" } });
    await waitFor(() => expect(main().length).toBe(3));
    await resolve(1, 50); // Massachusetts, passed over: no curve asked
    await resolve(2, 70);
    await waitFor(() => expect(curves.map(stateOf)).toEqual(["TX", "NY"]));

    fireEvent.change(location(), { target: { value: "MA" } });
    // Its headline waits for its curve to be asked for, as a new answer does.
    expect(screen.getByRole("heading", { name: "Calculating..." })).toBeInTheDocument();
    await waitFor(() => expect(curves.map(stateOf)).toEqual(["TX", "NY", "MA"]));
    expect(screen.getByText("Your $1,000 gift costs you $950 in 2026.")).toBeInTheDocument();
    expect(main().length).toBe(3); // the headline came from the cache
  });

  it("does not show a passed-over answer's headline from a step", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MA" } });
    await waitFor(() => expect(main().length).toBe(2));
    fireEvent.change(location(), { target: { value: "TX" } });
    await resolve(1, 50); // Massachusetts, passed over
    fireEvent.click(screen.getByRole("button", { name: "Edit Where you live" }));
    fireEvent.change(screen.getByLabelText("State"), { target: { value: "MA" } });
    // No chart placeholder spins for a curve nobody asked for.
    expect(
      screen.queryByText("Your $1,000 gift costs you $950 in 2026."),
    ).not.toBeInTheDocument();
    expect(screen.queryByText(/Loading the chart/)).not.toBeInTheDocument();
  });

  it("shows the loading state while a change waits to recalculate", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MA" } });
    expect(main().length).toBe(1);
    expect(screen.getByRole("heading", { name: "Calculating..." })).toBeInTheDocument();
  });

  it("asks once when Calculate is clicked while a change waits", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MA" } });
    fireEvent.click(calculate());
    await soon();
    expect(main().length).toBe(2);
    await settle();
    expect(main().length).toBe(2);
    expect(stateOf(main()[1].request)).toBe("MA");
  });

  it("drops a waiting recalculation when a step is opened", async () => {
    await openTexas();
    const wages = screen.getByLabelText("Wages and salaries, not counting tips");
    fireEvent.change(wages, { target: { value: "90000" } });
    fireEvent.blur(wages);
    fireEvent.click(screen.getByRole("button", { name: "Edit Age" }));
    expect(screen.getByRole("heading", { name: "Your household" })).toBeInTheDocument();
    await settle();
    expect(main().length).toBe(1);
    expect(screen.getByRole("button", { name: "Continue" })).toBeEnabled();
  });

  it("shows a cached answer free of an abandoned request's loading or error", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MA" } });
    await waitFor(() => expect(main().length).toBe(2));
    fireEvent.change(location(), { target: { value: "TX" } });
    expect(screen.getByText("Your $1,000 gift costs you $1,000 in 2026.")).toBeInTheDocument();
    expect(window.location.search).toContain("state=TX");
    expect(calculate()).toBeEnabled();
    await settle();
    // Texas's headline is on hand and its curve on the way: neither is asked again.
    expect(main().length).toBe(2);
    expect(curves.map(stateOf)).toEqual(["TX"]);

    await act(async () => main()[1].reject(new Error("busy")));
    expect(screen.getByText("Your $1,000 gift costs you $1,000 in 2026.")).toBeInTheDocument();
    expect(screen.queryByText(BANNER)).not.toBeInTheDocument();
    // Massachusetts, the answer that failed, is asked again, and its error
    // shows if it fails again.
    fireEvent.change(location(), { target: { value: "MA" } });
    expect(screen.queryByText(BANNER)).not.toBeInTheDocument();
    expect(screen.getByText(CALCULATING)).toBeInTheDocument();
    await waitFor(() => expect(main().length).toBe(3));
    await act(async () => main()[2].reject(new Error("busy")));
    expect(screen.getByText(BANNER)).toBeInTheDocument();
    expect(screen.queryByText(CALCULATING)).not.toBeInTheDocument();
  });

  // Coming back to answers whose request is still out, at either stage,
  // joins that request: one request, and nothing left loading once it ends.
  it.each([
    ["headline", "fails"],
    ["headline", "succeeds, then its chart fails"],
    ["chart", "fails"],
    ["chart", "succeeds"],
  ])("joins the request out for answers come back to (%s %s)", async (stage, outcome) => {
    await openTexas();
    const isMA = (request: SavingsRequest) => stateOf(request) === "MA";
    fireEvent.change(location(), { target: { value: "MA" } });
    await waitFor(() => expect(main().length).toBe(2));
    if (stage === "chart") {
      await resolve(1, 50);
      await waitFor(() => expect(curves.filter(isMA)).toHaveLength(1));
    }
    fireEvent.change(location(), { target: { value: "TX" } });
    fireEvent.change(location(), { target: { value: "MA" } });
    expect(
      screen.queryByText(stage === "headline" ? CALCULATING : "Your $1,000 gift costs you $950 in 2026."),
    ).toBeInTheDocument();
    await settle();
    expect(main().filter((call) => isMA(call.request))).toHaveLength(1);

    const maCurve = () => curveCalls[curves.findIndex(isMA)];
    if (stage === "headline" && outcome === "fails") {
      await act(async () => main()[1].reject(new Error("busy")));
      expect(screen.getByText(BANNER)).toBeInTheDocument();
    } else {
      if (stage === "headline") await resolve(1, 50);
      await waitFor(() => expect(curves.filter(isMA)).toHaveLength(1));
      if (outcome === "succeeds") {
        await act(async () => maCurve().resolve(curveFor(curves.find(isMA)!, 50)));
      } else {
        await act(async () => maCurve().reject(new Error("busy")));
        expect(screen.getAllByText(FAILED).length).toBeGreaterThan(0);
      }
      expect(screen.getByText("Your $1,000 gift costs you $950 in 2026.")).toBeInTheDocument();
    }
    expect(screen.queryByText(CALCULATING)).not.toBeInTheDocument();
    expect(screen.queryAllByText(LOADING)).toHaveLength(0);
    expect(curves.filter(isMA).length).toBeLessThanOrEqual(1);
  });

  it("shows the loading state and failure of the answers on screen", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MA" } });
    await waitFor(() => expect(main().length).toBe(2));
    fireEvent.change(location(), { target: { value: "NY" } });
    await waitFor(() => expect(main().length).toBe(3));
    await act(async () => main()[2].reject(new Error("busy")));
    expect(screen.getByText(BANNER)).toBeInTheDocument();
    // Back to Massachusetts, still out, from the household step: New York's
    // failure goes, and Massachusetts's wait shows.
    fireEvent.click(screen.getByRole("button", { name: "Edit Where you live" }));
    fireEvent.change(screen.getByLabelText("State"), { target: { value: "MA" } });
    expect(screen.queryByText(BANNER)).not.toBeInTheDocument();
    expect(screen.getByText(CALCULATING)).toBeInTheDocument();
    await act(async () => main()[1].reject(new Error("busy")));
    expect(screen.getByText(BANNER)).toBeInTheDocument();
    expect(screen.queryByText(CALCULATING)).not.toBeInTheDocument();
  });

  it("joins the request out for an equal gift, with no wait shown over it", async () => {
    window.history.replaceState(null, "", "/?pledge=10&income=75000&state=TX&year=2026");
    const App = (await import("../../App")).default;
    render(<App />);
    await waitFor(() => expect(main().length).toBe(1));
    // 10.0001% of $75,000 still asks about a $7,500 gift.
    const share = screen.getByRole("spinbutton", { name: "Gift %" });
    fireEvent.change(share, { target: { value: "10.0001" } });
    fireEvent.blur(share);
    await resolve(0, 750);
    // The result is labelled with the answer on screen.
    expect(
      screen.getByText("Giving 10.0001% of your income ($7,500) costs you $6,750 in 2026."),
    ).toBeInTheDocument();
    expect(screen.queryByText(CALCULATING)).not.toBeInTheDocument();
    await settle();
    expect(main().length).toBe(1);
    expect(curves).toHaveLength(1);
  });

  it("holds a waiting recalculation while the UK calculator shows", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MA" } });
    fireEvent.click(screen.getByRole("button", { name: "United Kingdom" }));
    await settle();
    expect(main().length).toBe(1);
    expect(window.location.search).toContain("state=TX");

    fireEvent.click(screen.getByRole("button", { name: "United States" }));
    await waitFor(() => expect(main().length).toBe(2));
    expect(stateOf(main()[1].request)).toBe("MA");
    await resolve(1, 50);
    await waitFor(() => expect(window.location.search).toContain("state=MA"));
  });

  it.each([
    ["the gift", TEXAS, () => screen.getByRole("spinbutton", { name: "Gift" }), 1_000],
    [
      "wages",
      TEXAS,
      () => screen.getByLabelText("Wages and salaries, not counting tips"),
      75_000,
    ],
    [
      "a spouse's wages",
      MARRIED,
      () => screen.getByLabelText("Your spouse's wages, not counting tips"),
      20_000,
    ],
  ])("keeps %s when left holding text that is not a number", async (_, link, field, saved) => {
    await openTexas(link);
    const submit = vi.spyOn(HTMLFormElement.prototype, "requestSubmit");
    try {
      const input = field();
      // A browser reads 75000e as empty, flagged as bad input; jsdom cannot
      // type it, so the flag is set by hand.
      Object.defineProperty(input, "validity", { value: { badInput: true } });
      fireEvent.change(input, { target: { value: "" } });
      fireEvent.keyDown(input, { key: "Enter" });
      await settle();
      // Enter neither calculates nor puts the saved answer back: the text
      // stays for the user to fix.
      expect(submit).not.toHaveBeenCalled();
      expect(input).toHaveValue(null);
      expect(main().length).toBe(1);
      fireEvent.blur(input);
      expect(input).toHaveValue(saved);
      await settle();
      expect(main().length).toBe(1);
      expect(
        screen.getByText("Your $1,000 gift costs you $1,000 in 2026."),
      ).toBeInTheDocument();
    } finally {
      submit.mockRestore();
    }
  });
  it.each(["Enter", "Calculate"])(
    "asks once on %s, and not again when that request fails",
    async (how) => {
      await openTexas();
      const gift = screen.getByRole("spinbutton", { name: "Gift" });
      fireEvent.change(gift, { target: { value: "2000" } });
      if (how === "Enter") {
        fireEvent.keyDown(gift, { key: "Enter" });
      } else {
        fireEvent.blur(gift);
        fireEvent.click(calculate());
      }
      await soon();
      expect(main().length).toBe(2);
      // Fails before the in-place wait would have run out: had the wait
      // been left running, it would ask again.
      await act(async () => main()[1].reject(new Error("busy")));
      await settle();
      expect(main().length).toBe(2);
      expect(screen.getByText(BANNER)).toBeInTheDocument();
    },
  );

  it("shows no result for a share of income that cannot be calculated", async () => {
    // 1% of $40 rounds to a $0 gift, the same request as 0%, which is no
    // answer at all.
    window.history.replaceState(null, "", "/?pledge=1&income=40&state=TX&year=2026");
    const App = (await import("../../App")).default;
    render(<App />);
    await waitFor(() => expect(main().length).toBe(1));
    expect(main()[0].request.donation_amount).toBe(0);
    await resolve(0, 0);
    await waitFor(() => expect(screen.getByText(/^Giving 1% of your income/)).toBeInTheDocument());

    const share = screen.getByRole("spinbutton", { name: "Gift %" });
    fireEvent.change(share, { target: { value: "" } });
    fireEvent.blur(share);
    expect(screen.queryByText(/^Giving/)).not.toBeInTheDocument();
    expect(window.location.search).toContain("pledge=1");
    await settle();
    expect(main().length).toBe(1);

    // Back to 1%: the result comes from the cache.
    fireEvent.change(share, { target: { value: "1" } });
    fireEvent.blur(share);
    expect(screen.getByText(/^Giving 1% of your income/)).toBeInTheDocument();
    await settle();
    expect(main().length).toBe(1);
  });

  it("gives a share of income that cannot be calculated no request's wait or result", async () => {
    window.history.replaceState(null, "", "/?pledge=1&income=40&state=TX&year=2026");
    const App = (await import("../../App")).default;
    render(<App />);
    await waitFor(() => expect(main().length).toBe(1));
    expect(screen.getByRole("heading", { name: CALCULATING })).toBeInTheDocument();

    const share = screen.getByRole("spinbutton", { name: "Gift %" });
    fireEvent.change(share, { target: { value: "" } });
    fireEvent.blur(share);
    expect(screen.queryByText(CALCULATING)).not.toBeInTheDocument();
    await act(async () => main()[0].reject(new Error("busy")));
    expect(screen.queryByText(BANNER)).not.toBeInTheDocument();
    expect(screen.queryByText(/^Giving/)).not.toBeInTheDocument();
    expect(window.location.search).not.toContain("pledge=0");
  });

  it("starts the clock again for a new answer", async () => {
    await openTexas();
    fireEvent.change(location(), { target: { value: "MA" } });
    await waitFor(() => expect(main().length).toBe(2));
    await waitFor(() => expect(screen.getByText("1s")).toBeInTheDocument(), {
      timeout: 3_000,
    });
    fireEvent.change(location(), { target: { value: "NY" } });
    expect(screen.getByText("0s")).toBeInTheDocument();
  });
});
