/**
 * The FAQ: what it renders, and that its numbers are the API's.
 *
 * The figures come from faqNumbers.json, which `bun run faq-numbers`
 * writes from the API it asks: the production API by default, or, for a
 * model update, the API the FAQ numbers CI job starts on localhost at the
 * locked versions. The file's `api` field records which.
 * lib/__tests__/faqNumbers.test.ts checks that file describes the
 * households the answers name.
 */

import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, it, expect, vi } from "vitest";
import Faq from "../faq/Faq";
import { FAQ_ITEMS, exampleHref } from "../faq/questions";
import { costHeadline } from "../Results";
import { US_FAQ_CASES } from "../../lib/faqCases";
import numbers from "../../lib/faqNumbers.json";
import { isReadyToCalculate, toCalculateRequest } from "../../lib/household";
import { DEFAULT_FORM_STATE, TAX_YEAR_OPTIONS } from "../../lib/types";
import { applySearchParams, toSearchParams } from "../../lib/urlState";

function renderFaq() {
  render(<Faq />);
  return screen.getByRole("region", { name: "Questions" });
}

/** The answer text under a question, read from the DOM. */
function answer(question: string): string {
  const summary = screen.getByText(question).closest("summary");
  const details = summary?.parentElement;
  if (!details) throw new Error(`No question "${question}"`);
  return (details.textContent ?? "").slice(question.length);
}

describe("FAQ", () => {
  it("renders every question as a closed disclosure", () => {
    const region = renderFaq();
    const disclosures = region.querySelectorAll("details");
    expect(disclosures).toHaveLength(FAQ_ITEMS.length);
    expect(FAQ_ITEMS.length).toBeGreaterThanOrEqual(6);
    expect(FAQ_ITEMS.length).toBeLessThanOrEqual(9);
    disclosures.forEach((details, index) => {
      expect(details.open).toBe(false);
      const summary = details.querySelector("summary");
      expect(summary?.textContent).toBe(FAQ_ITEMS[index].question);
    });
  });

  it("opens an answer when its question is activated", async () => {
    renderFaq();
    const question = "How does the bunching check work?";
    const details = screen.getByText(question).closest("details");
    expect(details?.open).toBe(false);
    await userEvent.click(screen.getByText(question));
    expect(details?.open).toBe(true);
  });

  it("has unique ids for its questions", () => {
    const ids = FAQ_ITEMS.map((item) => item.id);
    expect(new Set(ids).size).toBe(ids.length);
  });

  it("uses sentence case, no emoji and no pledge wording", () => {
    const region = renderFaq();
    const text = region.textContent ?? "";
    expect(text).not.toMatch(/pledge/i);
    expect(text).not.toMatch(/\p{Extended_Pictographic}/u);
    // Words after the first that may be capitalized: names and quoted labels.
    const proper = new Set(["GiveCalc", "Gift", "Aid", "Share"]);
    for (const { question } of FAQ_ITEMS) {
      const words = question.replace(/[^\p{L}\d\s-]/gu, "").split(/\s+/);
      expect(words[0][0]).toMatch(/\p{Lu}|\d/u);
      for (const word of words.slice(1)) {
        if (!proper.has(word)) expect(word, question).not.toMatch(/^\p{Lu}/u);
      }
    }
  });

  it("quotes the API's California figures", () => {
    renderFaq();
    expect(answer("Why did my gift save little or nothing?")).toContain(
      "A single 30-year-old in California earning $75,000 saves $220 by giving $1,000 in 2026, and the same $220 by giving $5,000. In 2025, the $1,000 gift saved nothing.",
    );
    expect(numbers.us.california.response.tax_savings).toBe(220);
    expect(numbers.us.californiaLarger.response.tax_savings).toBe(220);
    expect(numbers.us.california2025.response.tax_savings).toBe(0);
  });

  it("quotes the API's Florida figures", () => {
    renderFaq();
    expect(answer("Why did my gift save little or nothing?")).toContain(
      "Take a single 30-year-old earning $250,000 in Florida, which has no state income tax. Giving $40,000 instead of $30,000 in 2026 saves $3,200 more: 32 cents for each extra dollar. Giving $70,000 instead of $60,000 saves $2,400 more, 24 cents a dollar, because the larger gifts bring their taxable income into a lower bracket. Giving $160,000 instead of $150,000, which is 60% of their income, saves nothing more that year. With the larger gift, federal law lets them carry $11,250 forward for up to five years: the $10,000 above the limit and the $1,250 the 0.5% floor disallows. GiveCalc does not model carryforwards.",
    );
    const savings = (name: keyof typeof numbers.us) =>
      numbers.us[name].response.tax_savings;
    expect(Math.round(savings("floridaMore") - savings("florida"))).toBe(3_200);
    expect(
      Math.round(
        savings("floridaLowerBracketMore") - savings("floridaLowerBracket"),
      ),
    ).toBe(2_400);
    expect(savings("floridaOverLimit")).toBe(savings("floridaAtLimit"));
  });

  it("quotes the API's top-bracket figures", () => {
    renderFaq();
    const text = answer("What changed for 2026?");
    expect(text).toContain(
      "Giving $110,000 in 2026 saves $3,500 more than giving $100,000: 35 cents for each extra dollar.",
    );
    const extra =
      numbers.us.texasMore.response.tax_savings -
      numbers.us.texas.response.tax_savings;
    expect(Math.round(extra)).toBe(3_500);
    expect(Math.round((100 * extra) / 10_000)).toBe(35);
  });

  it("quotes the API's bunching figures", () => {
    renderFaq();
    expect(answer("How does the bunching check work?")).toContain(
      "Giving $30,000 in 2026 and nothing in 2027 saves $2,832 more in tax than giving $15,000 in each year.",
    );
    expect(Math.round(numbers.us.newYork.response.bunching.bunching_gain)).toBe(
      2_832,
    );
  });

  it("quotes the API's Gift Aid figures, as the results card does", () => {
    renderFaq();
    const text = answer("How does Gift Aid work in GiveCalc?");
    expect(text).toContain("With a Gift Aid declaration, a charity can claim");
    expect(text).toContain(
      "25p for every £1, so a £1,000 gift gives the charity £1,250. Your UK Income Tax and Capital Gains Tax for the tax year must together cover everything that charities and community amateur sports clubs can claim on your Gift Aid donations; otherwise HMRC can ask you to pay the difference.",
    );
    expect(text).toContain(
      "earning £70,000 who gives £1,000 in 2026/27 saves £250. One earning £35,000 saves nothing",
    );
    expect(numbers.uk.higherRate.response.tax_savings).toBe(250);
    expect(numbers.uk.basicRate.response.tax_savings).toBe(0);
    // The charity's £1,250 is the figure the results headline gives.
    const { headline } = costHeadline(
      { ...numbers.uk.higherRate.response, donation_amount: 1_000 },
      "GBP",
      2026,
    );
    expect(headline).toContain("worth £1,250 to a charity");
  });

  it("quotes the rules it states", () => {
    renderFaq();
    const text = answer("What changed for 2026?");
    expect(text).toContain("up to $1,000 of cash gifts, or $2,000 on a joint return.");
    expect(text).toContain("above 0.5% of their adjusted gross income");
    expect(text).toContain(
      "reaches the top 37% bracket give up 2/37 of their itemized deductions, up to 2/37 of their income in that bracket.",
    );
    expect(answer("How does Gift Aid work in GiveCalc?")).toContain(
      "tapers the personal allowance above £100,000",
    );
    expect(answer("How does Gift Aid work in GiveCalc?")).toContain(
      "where relief starts at the 21% intermediate rate",
    );
    expect(answer("Why did my gift save little or nothing?")).toContain(
      "If you itemize, the federal deduction for cash gifts to qualifying public charities is generally limited to 60% of your adjusted gross income for the year. Giving more than the limit adds no deduction for that year. From 2026, itemizers then subtract 0.5% of that income from the gifts the percentage limits allow.",
    );
    expect(answer("Why did my gift save little or nothing?")).toContain(
      "“Average savings per extra dollar” is the reduction in net taxes per dollar over the next $100 above your gift. The range widens when the gap between your taxes and benefits at your gift is about $500,000 or more. A negative rate means the model estimates that giving more increases net taxes, including at model-choice artifacts where an itemization election flip overlooks a state non-itemizer subtraction.",
    );
    expect(answer("What does GiveCalc leave out?")).toContain(
      "For itemizers, federal law lets you carry eligible gifts above the annual deduction limit forward for up to five years;",
    );
  });

  it("links each US example to the calculator while it offers the year", () => {
    const region = renderFaq();
    // Links show only while the calculator offers the example's year.
    const links = within(region).queryAllByRole("link", { name: /example/ });
    for (const link of links) {
      expect(link.getAttribute("href")).toMatch(/^\?amount=\d+&income=\d+&state=[A-Z]{2}&/);
    }
    // Each example link says where it goes.
    const names = links.map((link) => link.textContent);
    expect(new Set(names).size).toBe(names.length);
    const form = US_FAQ_CASES.california;
    expect(exampleHref(form, [2025, 2026, 2027])).toBe(`?${toSearchParams(form)}`);
    expect(exampleHref(form, [2027, 2028, 2029])).toBeNull();
  });

  it("opens the $70,000 Florida example, which the app reads back to the FAQ's request", () => {
    const region = renderFaq();
    const link = within(region).queryByRole("link", { name: "Open the $70,000 Florida example" });
    const form = US_FAQ_CASES.floridaLowerBracketMore;
    if (!TAX_YEAR_OPTIONS.includes(form.household.year)) {
      // The year selector no longer offers the example's year, so the FAQ
      // drops the link rather than open a different year.
      expect(link).toBeNull();
      return;
    }
    const href = link?.getAttribute("href") ?? "";
    expect(Object.fromEntries(new URLSearchParams(href))).toMatchObject({
      amount: "70000",
      income: "250000",
      state: "FL",
      year: "2026",
    });
    // What App does with the link on load (App.tsx).
    const opened = applySearchParams(DEFAULT_FORM_STATE, href);
    expect(isReadyToCalculate(opened)).toBe(true);
    expect(toCalculateRequest(opened)).toEqual(
      numbers.us.floridaLowerBracketMore.request,
    );
  });

  it("keeps the 2026 answer and calculator link when 2026 becomes last year", async () => {
    vi.useFakeTimers({ toFake: ["Date"] });
    try {
      vi.setSystemTime(new Date(2027, 0, 1, 12));
      vi.resetModules();
      const { default: DatedFaq } = await import("../faq/Faq");
      const { applySearchParams } = await import("../../lib/urlState");
      const { DEFAULT_FORM_STATE } = await import("../../lib/types");
      render(<DatedFaq />);
      expect(answer("What changed for 2026?")).toContain(
        "Three federal rules took effect in 2026",
      );
      const href = screen.getByRole("link", { name: "Open the Texas example" })
        .getAttribute("href") ?? "";
      expect(applySearchParams(DEFAULT_FORM_STATE, href).household.year).toBe(2026);
    } finally {
      vi.useRealTimers();
    }
  });

  it("links to the public code", () => {
    const region = renderFaq();
    const hrefs = within(region)
      .getAllByRole("link")
      .map((link) => link.getAttribute("href"));
    expect(hrefs).toEqual(
      expect.arrayContaining([
        "https://github.com/PolicyEngine/givecalc",
        "https://github.com/PolicyEngine/policyengine-us",
        "https://github.com/PolicyEngine/policyengine-uk",
      ]),
    );
  });
});
