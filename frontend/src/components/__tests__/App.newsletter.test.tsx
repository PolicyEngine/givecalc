/**
 * The newsletter sign-up shows with an answer and only then, for the
 * calculator on screen, and Enter in it doesn't calculate.
 */

import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { act, cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import App from "../../App";

globalThis.ResizeObserver ??= class {
  observe() {}
  unobserve() {}
  disconnect() {}
} as unknown as typeof ResizeObserver;

type Call = { gift: number; resolve: () => void; reject: () => void };
const us: Call[] = [];
const uk: Call[] = [];

const figures = {
  year: 2026,
  baseline_net_tax: 10_000,
  net_tax_at_donation: 9_800,
  tax_savings: 200,
  baseline_net_income: 60_000,
  net_income_after_donation: 59_200,
};

vi.mock("../../lib/api", async (importOriginal) => {
  const actual = await importOriginal<typeof import("../../lib/api")>();
  const answer = (list: Call[], gift: number, extra: object) =>
    new Promise((resolve, reject) => {
      list.push({
        gift,
        resolve: () => resolve({ ...figures, ...extra }),
        reject: () => reject(new Error("busy")),
      });
    });
  return {
    ...actual,
    calculateSavings: vi.fn((r: { donation_amount: number }) =>
      answer(us, r.donation_amount, { donation_amount: r.donation_amount, bunching: null }),
    ),
    calculateUKSavings: vi.fn((r: { gift_aid: number }) =>
      answer(uk, r.gift_aid, { gift_aid: r.gift_aid }),
    ),
    // The charts follow the headline; these tests leave them loading.
    calculateDonation: vi.fn(() => new Promise(() => {})),
    calculateUKDonation: vi.fn(() => new Promise(() => {})),
  };
});

const button = () => screen.queryByRole("button", { name: "Subscribe" });
const email = () => screen.getByLabelText<HTMLInputElement>("Email address");
const country = () => document.querySelector<HTMLInputElement>("input[name=COUNTRY]")?.value;
const settle = (go: () => void) => act(async () => go());

describe("newsletter sign-up on the page", () => {
  beforeEach(() => {
    us.length = 0;
    uk.length = 0;
    window.history.replaceState(null, "", "/#amount=1000&income=75000&state=TX&year=2026");
  });
  afterEach(cleanup);

  it("shows with a US answer, and keeps a half-typed address while the next one loads", async () => {
    render(<App />);
    await waitFor(() => expect(us).toHaveLength(1));
    expect(button()).not.toBeInTheDocument();
    await settle(us[0].resolve);
    expect(button()).toBeInTheDocument();
    expect(country()).toBe("United States of America");
    fireEvent.change(email(), { target: { value: "donor@" } });

    // Another gift: the box goes while the answer does, and comes back.
    fireEvent.click(screen.getByRole("button", { name: /Edit Gift/ }));
    fireEvent.change(screen.getByLabelText("How much do you plan to give?"), {
      target: { value: "2000" },
    });
    expect(button()).not.toBeInTheDocument();
    for (let i = 0; i < 4; i++) fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    fireEvent.click(screen.getByRole("button", { name: "Calculate tax impact" }));
    await waitFor(() => expect(us.some((c) => c.gift === 2000)).toBe(true));
    expect(button()).not.toBeInTheDocument();
    await settle(us.find((c) => c.gift === 2000)!.resolve);
    expect(button()).toBeInTheDocument();
    expect(email()).toHaveValue("donor@");
    expect(window.location.href).not.toContain("donor");

    // The UK calculator has no answer yet, so nothing to sign up under.
    fireEvent.click(screen.getByRole("button", { name: "United Kingdom" }));
    expect(button()).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "United States" }));
    expect(button()).toBeInTheDocument();
    expect(email()).toHaveValue("donor@");
  });

  it("stays away when the calculation fails", async () => {
    render(<App />);
    await waitFor(() => expect(us).toHaveLength(1));
    await settle(us[0].reject);
    await waitFor(() =>
      expect(screen.getByText(/The calculation didn't finish/)).toBeInTheDocument(),
    );
    expect(button()).not.toBeInTheDocument();
  });

  it("shows with a UK answer, marks the UK, and leaves Enter to the form", async () => {
    window.history.replaceState(null, "", "/");
    render(<App />);
    fireEvent.click(screen.getByRole("button", { name: "United Kingdom" }));
    expect(button()).not.toBeInTheDocument();
    fireEvent.change(screen.getByPlaceholderText("Enter amount"), {
      target: { value: "1000" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Enter household info" }));
    const income = screen.getByPlaceholderText("Enter annual income");
    fireEvent.change(income, { target: { value: "50000" } });
    fireEvent.keyDown(income, { key: "Enter" });
    await waitFor(() => expect(uk).toHaveLength(1));
    await settle(uk[0].resolve);
    expect(button()).toBeInTheDocument();
    expect(country()).toBe("United Kingdom");

    // Enter signs up, from the field and from the button.
    const submitted = vi.fn((e: Event) => e.preventDefault());
    email().form!.addEventListener("submit", submitted);
    const user = userEvent.setup();
    await user.type(email(), "donor@example.org{Enter}");
    expect(submitted).toHaveBeenCalledTimes(1);
    button()!.focus();
    await user.keyboard("{Enter}");
    expect(submitted).toHaveBeenCalledTimes(2);
    expect(uk).toHaveLength(1);
    // Elsewhere on the page, the calculator still takes Enter. fireEvent
    // returns false when the page cancels the key.
    expect(fireEvent.keyDown(document.body, { key: "Enter" })).toBe(false);
  });
});
