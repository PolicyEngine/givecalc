/**
 * The cost headline and bunching sentence.
 *
 * Figures in these examples come from policyengine-us 2.154.3 and
 * policyengine-uk 2.134.6 runs of the 2026-10-16 GiveCalc review's
 * households.
 */

import { describe, it, expect } from "vitest";
import { bunchingSentence, costHeadline } from "../Results";
import type { CalculateResponse } from "../../lib/types";

function response(gift: number, savings: number): CalculateResponse {
  return {
    donation_amount: gift,
    baseline_net_tax: 0,
    net_tax_at_donation: -savings,
    tax_savings: savings,
    marginal_savings_rate: 0,
    baseline_net_income: 0,
    net_income_after_donation: 0,
    curve: [],
  };
}

describe("costHeadline", () => {
  it("states the Iowa gain when savings exceed the gift", () => {
    expect(costHeadline(response(10, 182.580078125), "USD", 2026)).toEqual({
      headline: "Your $10 gift leaves you $173 better off in 2026.",
      detail: "Lower taxes cover $183, or 1826% of the gift.",
    });
  });

  it("states the Kansas tax increase", () => {
    expect(costHeadline(response(100, -5), "USD", 2026)).toEqual({
      headline: "Your $100 gift costs you $105 in 2026.",
      detail: "Your taxes increase by $5 at this gift size.",
    });
  });

  it("keeps small nonzero changes visible", () => {
    expect(costHeadline(response(1, -0.05), "USD", 2026).detail).toBe(
      "Your taxes increase by less than $1 at this gift size.",
    );
    expect(costHeadline(response(10, 10.05), "USD", 2026).headline).toBe(
      "Your $10 gift leaves you less than $1 better off in 2026.",
    );
  });

  it("states the cost of giving a share of income", () => {
    const { headline, detail } = costHeadline(
      response(15_000, 1_589),
      "USD",
      2026,
      10,
    );
    expect(headline).toBe(
      "Giving 10% of your income ($15,000) costs you $13,411 in 2026.",
    );
    expect(detail).toBe("Lower taxes cover $1,589, or 11% of the gift.");
  });

  it("says when taxes don't change", () => {
    const { headline, detail } = costHeadline(
      response(1_000, 0),
      "USD",
      2025,
    );
    expect(headline).toBe("Your $1,000 gift costs you $1,000 in 2025.");
    expect(detail).toBe("Your taxes don't change at this gift size.");
  });

  it("credits the charity, not the donor, with basic-rate relief", () => {
    const { headline, detail } = costHeadline(
      response(1_000, 0),
      "GBP",
      2026,
    );
    expect(headline).toBe(
      "Your £1,000 gift is worth £1,250 to a charity that claims Gift Aid, and costs you £1,000.",
    );
    expect(detail).toContain("relief goes to the charity");
  });

  it("shows a higher-rate donor's reclaim", () => {
    const { headline, detail } = costHeadline(
      response(2_000, 500),
      "GBP",
      2026,
    );
    expect(headline).toContain("costs you £1,500");
    expect(detail).toBe("You reclaim £500 through your tax return.");
  });
});

describe("bunchingSentence", () => {
  it("states the gain when bunching pays", () => {
    expect(
      bunchingSentence(
        { everyYearSavings: 3_021, bunchedSavings: 5_853, gain: 2_832 },
        15_000,
        2026,
      ),
    ).toBe(
      "Giving $30,000 in 2026 and nothing in 2027 saves $2,832 more in tax than giving $15,000 in each year.",
    );
  });

  it("states a small gain exactly", () => {
    expect(
      bunchingSentence(
        { everyYearSavings: 16_530, bunchedSavings: 16_531, gain: 1 },
        30_000,
        2026,
      ),
    ).toBe(
      "Giving $60,000 in 2026 and nothing in 2027 saves $1 more in tax than giving $30,000 in each year.",
    );
  });

  it("says bunching costs tax when the gain is negative", () => {
    expect(
      bunchingSentence(
        { everyYearSavings: 4_000, bunchedSavings: 3_000, gain: -1_000 },
        10_000,
        2026,
      ),
    ).toBe(
      "Giving $20,000 in 2026 and nothing in 2027 costs $1,000 more in tax than giving $10,000 in each year.",
    );
  });

  it("says when bunching makes no difference", () => {
    expect(
      bunchingSentence(
        { everyYearSavings: 440, bunchedSavings: 440, gain: 0 },
        1_000,
        2026,
      ),
    ).toBe(
      "Giving $2,000 in 2026 and nothing in 2027 leaves your taxes the same as giving $1,000 in each year.",
    );
  });
});
