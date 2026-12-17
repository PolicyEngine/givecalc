/**
 * The US form on policyengine-household-wizard: one question per step, a
 * review, and validation that routes to the step with the problem.
 */

import { useState } from "react";
import { describe, it, expect, vi } from "vitest";
import { act, render, screen, fireEvent, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { TIPPED_OCCUPATIONS } from "policyengine-household-wizard/us-household";
import InputForm from "../InputForm";
import { STATES } from "../../lib/api";
import { applySearchParams } from "../../lib/urlState";
import { toCalculateRequest } from "../../lib/household";
import { blankForm, type FormState } from "../../lib/types";

/** A blank form with a $5,000 gift, so tests can move past the first step. */
function withGift(form: FormState = blankForm(2026)): FormState {
  return { ...form, donation_amount: 5000 };
}

function Harness({
  initial = withGift(),
  onCalculate = vi.fn(),
  prefilled = false,
  onChange,
}: {
  initial?: FormState;
  onCalculate?: () => void;
  prefilled?: boolean;
  onChange?: (form: FormState) => void;
}) {
  const [form, setForm] = useState(initial);
  return (
    <InputForm
      formState={form}
      setFormState={(next) => {
        setForm(next);
        onChange?.(next);
      }}
      states={STATES.states}
      onCalculate={onCalculate}
      isCalculating={false}
      prefilled={prefilled}
    />
  );
}

const next = () => fireEvent.click(screen.getByRole("button", { name: "Continue" }));
const type = (label: string | RegExp, value: string) =>
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
const choose = (name: string | RegExp) =>
  fireEvent.click(screen.getByRole("radio", { name }));
const SHARE_OF_INCOME = /^Share of income/;

/** Answer every step for a single New Yorker giving 10% of $150,000. */
function fillSingleNewYorker() {
  choose(SHARE_OF_INCOME); // 10% unless changed
  next();
  type("State", "NY");
  choose("Single");
  type("Your age", "40");
  next();
  type("Wages and salaries, not counting tips", "150000");
  next();
  choose("No");
  next();
}

describe("InputForm", () => {
  it("asks for a specific amount first, as step 1 of 5", () => {
    render(<Harness initial={blankForm(2026)} />);
    expect(screen.getByRole("radio", { name: "Specific amount" })).toHaveAttribute(
      "aria-checked",
      "true",
    );
    expect(screen.getByLabelText("How much do you plan to give?")).toBeInTheDocument();
    expect(screen.getByTestId("pe-wizard-progress-step")).toHaveTextContent("Step 1 of 5");
    expect(screen.getByRole("heading", { name: "Your gift" })).toBeInTheDocument();
    next();
    expect(screen.getByRole("alert")).toHaveTextContent("Enter how much you plan to give.");
  });

  it("offers a share of income as the second option, at 10% unless changed", () => {
    render(<Harness initial={blankForm(2026)} />);
    const [first, second] = screen.getAllByRole("radio");
    expect(first).toHaveAccessibleName("Specific amount");
    expect(second).toHaveAccessibleName(/Share of income/);
    choose(SHARE_OF_INCOME);
    expect(screen.getByLabelText("What share of your income do you give?")).toHaveValue(10);
    expect(screen.queryByText(/pledge/i)).not.toBeInTheDocument();
  });

  it("lists every state and stays on the step until it is answered", () => {
    render(<Harness />);
    next();
    const select = screen.getByLabelText("State");
    expect(select.querySelectorAll("option")).toHaveLength(STATES.states.length + 1);
    next();
    const alert = screen.getByRole("alert");
    expect(alert).toHaveTextContent("Choose your state.");
    expect(alert).toHaveTextContent("Choose your marital status.");
    expect(alert).toHaveTextContent("Enter your age.");
    expect(screen.getByRole("heading", { name: "Your household" })).toBeInTheDocument();
    // Each problem is tied to its field.
    const state = screen.getByLabelText("State");
    expect(state).toHaveAttribute("aria-invalid", "true");
    expect(state).toHaveAccessibleDescription("Choose your state.");
    expect(screen.getByRole("radiogroup", { name: "Marital status" })).toHaveAttribute(
      "aria-invalid",
      "true",
    );
  });

  it("asks marital status, not filing status, and the spouse's age when married", () => {
    render(<Harness />);
    next();
    expect(screen.queryByText(/filing status/i)).not.toBeInTheDocument();
    expect(screen.queryByLabelText("Your spouse's age")).not.toBeInTheDocument();
    choose("Married");
    expect(screen.getByLabelText("Your spouse's age")).toBeInTheDocument();
    choose("Single");
    expect(screen.queryByLabelText("Your spouse's age")).not.toBeInTheDocument();
  });

  it("asks each dependent's age, and keeps the others' when one is removed", () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    next();
    const add = screen.getByRole("button", { name: "Add a dependent" });
    fireEvent.click(add);
    fireEvent.click(add);
    type("Age of dependent 1", "4");
    type("Age of dependent 2", "12");
    const ages = () =>
      (onChange.mock.calls.at(-1)?.[0] as FormState).household.people
        .filter((p) => p.kind === "dependent")
        .map((p) => p.age);
    expect(ages()).toEqual([4, 12]);
    fireEvent.click(screen.getByRole("button", { name: "Remove a dependent" }));
    expect(ages()).toEqual([4]);
    expect(screen.queryByLabelText("Age of dependent 2")).not.toBeInTheDocument();
  });

  it("keeps adults first when a spouse is added after the children", () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    next();
    fireEvent.click(screen.getByRole("button", { name: "Add a dependent" }));
    choose("Married");
    const people = (onChange.mock.calls.at(-1)?.[0] as FormState).household.people;
    expect(people.map((p) => p.kind)).toEqual(["adult", "adult", "dependent"]);
  });

  it("offers counties for the state, with the New York City hint", () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    next();
    type("State", "NY");
    expect(screen.getByLabelText("County (optional)")).toBeInTheDocument();
    expect(screen.getByText(/Brooklyn is Kings County/)).toBeInTheDocument();
    type("County (optional)", "KINGS_COUNTY_NY");
    type("State", "NJ");
    expect((onChange.mock.calls.at(-1)?.[0] as FormState).household.county).toBeNull();
  });

  it("asks the tipped occupation only for tips, from the Treasury list", () => {
    render(<Harness />);
    next();
    next(); // errors keep us on the household step
    type("State", "NV");
    choose("Single");
    type("Your age", "30");
    next();
    fireEvent.click(
      screen.getByRole("button", { name: /Tips, self-employment and investment income/ }),
    );
    expect(screen.queryByLabelText("Occupation you received tips in")).not.toBeInTheDocument();
    type("Tips", "12000");
    const select = screen.getByLabelText("Occupation you received tips in");
    // A prompt, "Not on the list", and every listed occupation.
    expect(select.querySelectorAll("option")).toHaveLength(TIPPED_OCCUPATIONS.length + 2);
    expect(within(select).getByRole("option", { name: "Wait staff" })).toHaveValue("102");
    next();
    expect(screen.getByRole("alert")).toHaveTextContent(
      'Choose the occupation for your tips, or "Not on the list".',
    );
    type("Occupation you received tips in", "0");
    next();
    expect(screen.getByRole("heading", { name: "Your expenses" })).toBeInTheDocument();
  });

  it("reveals home costs only with Yes, and keeps them through a No", () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    next();
    type("State", "TX");
    choose("Single");
    type("Your age", "50");
    next();
    type("Wages and salaries, not counting tips", "90000");
    next();
    expect(screen.queryByLabelText("Mortgage interest paid in 2026")).not.toBeInTheDocument();
    choose("Yes");
    type("Mortgage interest paid in 2026", "18000");
    type("Property tax paid in 2026", "7000");
    expect((onChange.mock.calls.at(-1)?.[0] as FormState).household.people[0]).toMatchObject({
      mortgageInterest: 18000,
      realEstateTaxes: 7000,
    });
    choose("No");
    const no = onChange.mock.calls.at(-1)?.[0] as FormState;
    // Kept in the draft, left out of the request.
    expect(no.household.people[0].mortgageInterest).toBe(18000);
    expect(toCalculateRequest(no).household.people["adult-1"]).not.toHaveProperty(
      "home_mortgage_interest",
    );
    choose("Yes");
    expect(screen.getByLabelText("Mortgage interest paid in 2026")).toHaveValue(18000);
  });

  it("enters childcare without home costs, reviews it and keeps it in the calculation", () => {
    const onChange = vi.fn();
    const form = applySearchParams(blankForm(2026), "?amount=10&income=114150&state=IA&age=40&child_ages=8");
    render(<Harness initial={form} prefilled onChange={onChange} />);
    fireEvent.click(screen.getByRole("button", { name: /Edit Childcare costs/ }));
    expect(screen.getByRole("heading", { name: "Your expenses" })).toBeInTheDocument();
    expect(screen.getByRole("radio", { name: "No" })).toHaveAttribute("aria-checked", "true");
    type("Childcare costs in 2026", "3000");
    next();
    expect(screen.getByText("$3,000")).toBeInTheDocument();
    const entered = onChange.mock.calls.at(-1)?.[0] as FormState;
    expect(toCalculateRequest(entered).household.spm_units?.spm_unit).toHaveProperty(
      "spm_unit_pre_subsidy_childcare_expenses", { "2026": 3_000 },
    );
    fireEvent.click(screen.getByRole("button", { name: /Edit Childcare costs/ }));
    type("Childcare costs in 2026", "-1");
    next();
    expect(screen.getByLabelText("Childcare costs in 2026")).toHaveAttribute("aria-invalid", "true");
    expect(screen.getByRole("alert")).toHaveTextContent("Childcare costs must be a finite amount of $0 or more.");
    type("Childcare costs in 2026", "");
    next();
    expect(screen.getByRole("heading", { name: "Review and calculate" })).toBeInTheDocument();
    expect((onChange.mock.calls.at(-1)?.[0] as FormState).household.childcareExpenses).toBeUndefined();
  });

  it("brings back the spouse's answers after Married, Single, Married", () => {
    render(<Harness />);
    next();
    const married = screen.getByRole("radio", { name: "Married" });
    fireEvent.click(married);
    type("Your spouse's age", "38");
    // Arrow keys pass over Single on the way back.
    married.focus();
    fireEvent.keyDown(married, { key: "ArrowRight" });
    expect(screen.queryByLabelText("Your spouse's age")).not.toBeInTheDocument();
    fireEvent.keyDown(screen.getByRole("radio", { name: "Single" }), { key: "ArrowRight" });
    expect(screen.getByLabelText("Your spouse's age")).toHaveValue(38);
  });

  it("reviews every answer and calculates", () => {
    const onCalculate = vi.fn();
    render(<Harness onCalculate={onCalculate} />);
    fillSingleNewYorker();
    expect(screen.getByRole("heading", { name: "Review and calculate" })).toBeInTheDocument();
    // The gift, location, marital status and wages show in their controls.
    expect(screen.getByRole("spinbutton", { name: "Gift %" })).toHaveValue(10);
    expect(screen.getByText("$15,000 on the income you entered")).toBeInTheDocument();
    expect(screen.getByRole("combobox", { name: "Where you live" })).toHaveValue("NY");
    expect(screen.getByRole("combobox", { name: "Marital status" })).toHaveValue("single");
    expect(screen.getByLabelText("Wages and salaries, not counting tips")).toHaveValue(150_000);
    expect(screen.getByRole("button", { name: "Edit Age" })).toHaveTextContent("40");
    fireEvent.click(screen.getByRole("button", { name: "Calculate tax impact" }));
    expect(onCalculate).toHaveBeenCalledTimes(1);
  });

  it("goes back to a question from the review", () => {
    render(<Harness />);
    fillSingleNewYorker();
    fireEvent.click(screen.getByRole("button", { name: /Edit Where you live/ }));
    expect(screen.getByRole("heading", { name: "Your household" })).toBeInTheDocument();
  });

  it("opens a shared link on the review and calculates from there", () => {
    const onCalculate = vi.fn();
    const form = applySearchParams(blankForm(2026), "?pledge=10&income=150000&state=NY");
    render(<Harness initial={form} prefilled onCalculate={onCalculate} />);
    expect(screen.getByRole("heading", { name: "Review and calculate" })).toBeInTheDocument();
    fireEvent.click(screen.getByRole("button", { name: "Calculate tax impact" }));
    expect(onCalculate).toHaveBeenCalledTimes(1);
  });

  it("opens an incomplete shared link on the first question it leaves unanswered", () => {
    const onCalculate = vi.fn();
    const form = applySearchParams(blankForm(2026), "?pledge=10&state=NY");
    render(<Harness initial={form} prefilled onCalculate={onCalculate} />);
    expect(screen.getByRole("heading", { name: "Your income" })).toBeInTheDocument();
    next();
    expect(onCalculate).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("Enter your household's income.");
  });

  it("stops on the household step when an answer is removed", () => {
    const onCalculate = vi.fn();
    const form = applySearchParams(blankForm(2026), "?pledge=10&income=150000&state=NY");
    render(<Harness initial={form} prefilled onCalculate={onCalculate} />);
    fireEvent.click(screen.getByRole("button", { name: /Edit Age/ }));
    type("Your age", "");
    fireEvent.click(screen.getByRole("button", { name: "Continue" }));
    expect(onCalculate).not.toHaveBeenCalled();
    expect(screen.getByRole("alert")).toHaveTextContent("Enter your age.");
  });

  it("keeps focus in a field when a fixed answer is cleared to retype", () => {
    render(<Harness />);
    next();
    next(); // shows the household errors
    type("State", "NY");
    choose("Single");
    type("Your age", "40");
    // Every error is fixed, so the summary goes away.
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    const age = screen.getByLabelText("Your age");
    age.focus();
    type("Your age", "");
    expect(screen.queryByRole("alert")).not.toBeInTheDocument();
    expect(document.activeElement).toBe(age);
  });

  it("rejects negative interest and dividends, and allows a self-employment loss", () => {
    render(<Harness />);
    next();
    type("State", "TX");
    choose("Single");
    type("Your age", "40");
    next();
    type("Wages and salaries, not counting tips", "50000");
    fireEvent.click(
      screen.getByRole("button", { name: /Tips, self-employment and investment income/ }),
    );
    type("Self-employment income (negative for a loss)", "-2000");
    type("Taxable interest", "-500");
    next();
    expect(screen.getByRole("alert")).toHaveTextContent("Taxable interest cannot be negative.");
    expect(screen.getByRole("alert")).not.toHaveTextContent(/Self-employment/);
    type("Taxable interest", "500");
    next();
    expect(screen.getByRole("heading", { name: "Your expenses" })).toBeInTheDocument();
  });

  it("opens the extra incomes when one of them has a problem", () => {
    render(<Harness />);
    next();
    type("State", "NV");
    choose("Single");
    type("Your age", "30");
    next();
    fireEvent.click(
      screen.getByRole("button", { name: /Tips, self-employment and investment income/ }),
    );
    type("Tips", "500");
    // Close the section, then try to continue without the occupation.
    fireEvent.click(
      screen.getByRole("button", { name: /Tips, self-employment and investment income/ }),
    );
    next();
    expect(screen.getByLabelText("Occupation you received tips in")).toHaveAttribute(
      "aria-invalid",
      "true",
    );
  });

  it("keeps the extra incomes open, and focus in the field, once its problem is fixed", () => {
    render(<Harness />);
    next();
    type("State", "TX");
    choose("Single");
    type("Your age", "40");
    next();
    type("Wages and salaries, not counting tips", "50000");
    const extras = () =>
      screen.getByRole("button", { name: /Tips, self-employment and investment income/ });
    fireEvent.click(extras());
    type("Taxable interest", "-500");
    fireEvent.click(extras()); // closed again
    next(); // the error opens them
    const interest = screen.getByLabelText("Taxable interest");
    interest.focus();
    type("Taxable interest", ""); // cleared to retype
    expect(screen.getByLabelText("Taxable interest")).toBe(interest);
    expect(document.activeElement).toBe(interest);
    expect(extras()).toHaveAttribute("aria-expanded", "true");
  });

  it("does not check home costs after No, which leaves them out", () => {
    render(<Harness />);
    next();
    type("State", "TX");
    choose("Single");
    type("Your age", "40");
    next();
    type("Wages and salaries, not counting tips", "50000");
    next();
    choose("Yes");
    type("Mortgage interest paid in 2026", "-100");
    next();
    expect(screen.getByRole("alert")).toHaveTextContent("Mortgage interest cannot be negative.");
    choose("No");
    next();
    expect(screen.getByRole("heading", { name: "Review and calculate" })).toBeInTheDocument();
  });

  it("advances and calculates with Enter in any field", async () => {
    const user = userEvent.setup();
    const onCalculate = vi.fn();
    render(<Harness onCalculate={onCalculate} />);
    await user.clear(screen.getByLabelText("How much do you plan to give?"));
    await user.type(screen.getByLabelText("How much do you plan to give?"), "5000{Enter}");
    expect(screen.getByRole("heading", { name: "Your household" })).toBeInTheDocument();
    // Two number fields on this step: implicit submission needs a submit button.
    fireEvent.change(screen.getByLabelText("State"), { target: { value: "NY" } });
    choose("Single");
    await user.type(screen.getByLabelText("Your age"), "40{Enter}");
    expect(screen.getByRole("heading", { name: "Your income" })).toBeInTheDocument();
    await user.type(screen.getByLabelText("Wages and salaries, not counting tips"), "90000{Enter}");
    choose("Yes");
    await user.type(screen.getByLabelText("Mortgage interest paid in 2026"), "9000{Enter}");
    expect(screen.getByRole("heading", { name: "Review and calculate" })).toBeInTheDocument();
    await user.keyboard("{Enter}");
    expect(onCalculate).toHaveBeenCalledTimes(1);
  });

  it("does not move focus when the page loads, only between steps", () => {
    render(<Harness />);
    expect(document.activeElement).toBe(document.body);
    next();
    expect(document.activeElement).toBe(screen.getByRole("heading", { name: "Your household" }));
  });

  it("moves between and chooses cards with the arrow keys", () => {
    render(<Harness />);
    next();
    const single = screen.getByRole("radio", { name: "Single" });
    const married = screen.getByRole("radio", { name: "Married" });
    // One tab stop for the group.
    expect(single).toHaveAttribute("tabindex", "0");
    expect(married).toHaveAttribute("tabindex", "-1");
    single.focus();
    fireEvent.keyDown(single, { key: "ArrowRight" });
    expect(married).toHaveAttribute("aria-checked", "true");
    expect(document.activeElement).toBe(married);
    expect(married).toHaveAttribute("tabindex", "0");
    fireEvent.keyDown(married, { key: "ArrowRight" });
    expect(single).toHaveAttribute("aria-checked", "true");
  });

  it("requires a county in Maryland, where a blank one would mean a particular county", () => {
    render(<Harness />);
    next();
    type("State", "MD");
    choose("Single");
    type("Your age", "40");
    next();
    expect(screen.getByRole("alert")).toHaveTextContent("Choose your county.");
    expect(screen.getByLabelText("County")).toHaveAccessibleDescription(
      "Choose your county. Maryland's local income tax rate depends on your county.",
    );
    type("County", "MONTGOMERY_COUNTY_MD");
    next();
    expect(screen.getByRole("heading", { name: "Your income" })).toBeInTheDocument();
  });

  it("clears the occupation when tips are cleared", () => {
    const onChange = vi.fn();
    render(<Harness onChange={onChange} />);
    next();
    type("State", "NV");
    choose("Single");
    type("Your age", "30");
    next();
    fireEvent.click(
      screen.getByRole("button", { name: /Tips, self-employment and investment income/ }),
    );
    type("Tips", "500");
    type("Occupation you received tips in", "102");
    type("Tips", "");
    const person = (onChange.mock.calls.at(-1)?.[0] as FormState).household.people[0];
    expect(person.tipIncome).toBeUndefined();
    expect(person.tippedOccupationCode).toBeUndefined();
  });

  describe("changing an answer in the review", () => {
    /** A single Texan giving $1,000 on $75,000, opened on the review. */
    function renderReview(onCalculate = vi.fn(), onChange = vi.fn()) {
      const form = applySearchParams(
        blankForm(2026),
        "?amount=1000&income=75000&state=TX&year=2026",
      );
      render(
        <Harness initial={form} prefilled onCalculate={onCalculate} onChange={onChange} />,
      );
      expect(screen.getByRole("heading", { name: "Review and calculate" })).toBeInTheDocument();
      const last = () => onChange.mock.calls.at(-1)?.[0] as FormState;
      return { onCalculate, onChange, last };
    }

    it("changes the state in place and stays on the review", () => {
      const { last } = renderReview();
      fireEvent.change(screen.getByRole("combobox", { name: "Where you live" }), {
        target: { value: "MA" },
      });
      expect(last().household.state).toBe("MA");
      expect(screen.getByRole("heading", { name: "Review and calculate" })).toBeInTheDocument();
    });

    it("asks for a county in place where one changes the tax", () => {
      const { last } = renderReview();
      expect(screen.queryByLabelText(/^County/)).not.toBeInTheDocument();
      fireEvent.change(screen.getByRole("combobox", { name: "Where you live" }), {
        target: { value: "MD" },
      });
      expect(screen.getByText("Choose your county.")).toBeInTheDocument();
      fireEvent.change(screen.getByLabelText("County"), {
        target: { value: "MONTGOMERY_COUNTY_MD" },
      });
      expect(last().household.county).toBe("MONTGOMERY_COUNTY_MD");
      expect(screen.queryByText("Choose your county.")).not.toBeInTheDocument();
    });

    it("changes the gift when the field is left, not on each keystroke", () => {
      const { onChange, last } = renderReview();
      const gift = screen.getByRole("spinbutton", { name: "Gift" });
      fireEvent.change(gift, { target: { value: "2500" } });
      expect(onChange).not.toHaveBeenCalled();
      fireEvent.blur(gift);
      expect(onChange).toHaveBeenCalledTimes(1);
      expect(last().donation_amount).toBe(2500);
      // Leaving the field again, unchanged, changes nothing.
      fireEvent.blur(gift);
      expect(onChange).toHaveBeenCalledTimes(1);
    });

    it("puts the saved gift back on Escape", () => {
      const { onChange } = renderReview();
      const gift = screen.getByRole("spinbutton", { name: "Gift" });
      fireEvent.change(gift, { target: { value: "2500" } });
      fireEvent.keyDown(gift, { key: "Escape" });
      expect(gift).toHaveValue(1000);
      fireEvent.blur(gift);
      expect(onChange).not.toHaveBeenCalled();
    });

    it("changes the gift on Enter, then calculates the new answer", async () => {
      const user = userEvent.setup();
      const { onCalculate, onChange, last } = renderReview();
      const gift = screen.getByRole("spinbutton", { name: "Gift" });
      await user.clear(gift);
      await user.type(gift, "3000{Enter}");
      expect(last().donation_amount).toBe(3000);
      await waitFor(() => expect(onCalculate).toHaveBeenCalledTimes(1));
      // The new answer was in the form before the calculation was asked for.
      expect(onChange.mock.invocationCallOrder.at(-1)).toBeLessThan(
        onCalculate.mock.invocationCallOrder[0],
      );
      expect(screen.getByRole("heading", { name: "Review and calculate" })).toBeInTheDocument();
    });

    it("says how to apply a number being typed, inside the field", () => {
      const { onChange } = renderReview();
      const gift = screen.getByRole("spinbutton", { name: "Gift" });
      const hint = "Press Enter or leave the field to apply this number.";
      fireEvent.change(gift, { target: { value: "1000.0" } });
      // The same amount, written differently, is not a change.
      expect(screen.queryByText("Press Enter")).not.toBeInTheDocument();
      fireEvent.change(gift, { target: { value: "2000" } });
      expect(gift).toHaveAccessibleDescription(hint);
      // The note sits in the field's box, so nothing below it moves when
      // it goes, as it does when a click elsewhere leaves the field.
      expect(gift.parentElement).toContainElement(screen.getByText("Press Enter"));
      fireEvent.change(gift, { target: { value: "1000.0" } });
      fireEvent.blur(gift);
      expect(onChange).not.toHaveBeenCalled();
      expect(screen.queryByText("Press Enter")).not.toBeInTheDocument();
    });

    it("hides the saved share's dollar figure, keeping its space, while a new one is typed", () => {
      const form = applySearchParams(
        blankForm(2026),
        "?pledge=10&income=75000&state=TX&year=2026",
      );
      render(<Harness initial={form} prefilled />);
      const share = screen.getByRole("spinbutton", { name: "Gift %" });
      const figure = screen.getByText("$7,500 on the income you entered");
      expect(share).toHaveAccessibleDescription("$7,500 on the income you entered");
      // The same line stays in its place, so nothing below it moves. Without a
      // layout here, the style stands for that: `display: none` would give up
      // the space, and `opacity: 0` would leave the figure to screen readers.
      const expectHiddenInPlace = () => {
        expect(figure).toBeInTheDocument();
        expect(figure).toHaveTextContent("$7,500 on the income you entered");
        expect(figure).toHaveStyle({ visibility: "hidden" });
        expect(figure).not.toHaveStyle({ display: "none" });
      };
      fireEvent.change(share, { target: { value: "20" } });
      expectHiddenInPlace();
      expect(share).toHaveAccessibleDescription(
        "Press Enter or leave the field to apply this number.",
      );
      fireEvent.keyDown(share, { key: "Escape" });
      expect(figure).toBeVisible();
      // Unreadable text hides it too.
      Object.defineProperty(share, "validity", {
        configurable: true,
        value: { badInput: true },
      });
      fireEvent.change(share, { target: { value: "" } });
      expectHiddenInPlace();
      expect(share).toHaveAccessibleDescription(
        "Not a number. Leaving the field puts back the last answer.",
      );
      Object.defineProperty(share, "validity", {
        configurable: true,
        value: { badInput: false },
      });
      fireEvent.change(share, { target: { value: "20" } });
      fireEvent.blur(share);
      expect(screen.getByText("$15,000 on the income you entered")).toBeVisible();
      expect(share).toHaveAccessibleDescription("$15,000 on the income you entered");
    });

    it("says when the text typed is not a number", () => {
      renderReview();
      const wages = screen.getByLabelText("Wages and salaries, not counting tips");
      // A browser reads 75000e as empty, flagged as bad input.
      Object.defineProperty(wages, "validity", { value: { badInput: true } });
      fireEvent.change(wages, { target: { value: "" } });
      expect(wages).toHaveAccessibleDescription(
        "Not a number. Leaving the field puts back the last answer.",
      );
      expect(wages.parentElement).toContainElement(screen.getByText("Not a number"));
      expect(screen.queryByText("Press Enter")).not.toBeInTheDocument();
      fireEvent.blur(wages);
      expect(wages).toHaveValue(75_000);
      expect(screen.queryByText("Not a number")).not.toBeInTheDocument();
    });

    // As a browser does: the field reads as empty while it shows unreadable
    // text, and writing its value replaces that text.
    const typeUnreadable = (input: HTMLInputElement) => {
      let unreadable = true;
      const value = Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value")!;
      Object.defineProperty(input, "validity", {
        configurable: true,
        get: () => ({ badInput: unreadable }),
      });
      Object.defineProperty(input, "value", {
        configurable: true,
        get: () => value.get!.call(input),
        set: (next: string) => {
          unreadable = false;
          value.set!.call(input, next);
        },
      });
      // The value stays "", so React sends no change event: only the input
      // event carries it.
      fireEvent.input(input);
    };

    it.each(["blur", "Escape"])(
      "says so when a field that was empty gets text that is not a number, and clears it on %s",
      (leave) => {
        renderReview();
        fireEvent.change(screen.getByRole("combobox", { name: "Marital status" }), {
          target: { value: "married" },
        });
        const age = screen.getByLabelText<HTMLInputElement>("Your spouse's age");
        typeUnreadable(age);
        expect(screen.getByText("Not a number")).toBeInTheDocument();
        if (leave === "blur") fireEvent.blur(age);
        else fireEvent.keyDown(age, { key: "Escape" });
        expect(screen.queryByText("Not a number")).not.toBeInTheDocument();
        // The saved answer is empty, so React leaves the field alone: the
        // unreadable text goes only if the review clears it.
        expect(age.validity.badInput).toBe(false);
      },
    );

    it("says a cleared field's unreadable text is not a number, not to press Enter", () => {
      renderReview();
      const gift = screen.getByRole("spinbutton", { name: "Gift" });
      fireEvent.change(gift, { target: { value: "" } });
      expect(screen.getByText("Press Enter")).toBeInTheDocument();
      // Then "-", which the browser also reads as empty.
      typeUnreadable(gift as HTMLInputElement);
      expect(screen.getByText("Not a number")).toBeInTheDocument();
      expect(screen.queryByText("Press Enter")).not.toBeInTheDocument();
    });

    it.each([
      ["38", "Enter"],
      ["13", "blur"],
    ])(
      "keeps the spouse's age field on a return to the review (%s, %s)",
      async (age, how) => {
        const { onCalculate } = renderReview();
        fireEvent.change(screen.getByRole("combobox", { name: "Marital status" }), {
          target: { value: "married" },
        });
        fireEvent.click(screen.getByRole("button", { name: "Back" }));
        next();
        expect(
          screen.getByRole("heading", { name: "Review and calculate" }),
        ).toBeInTheDocument();
        const field = screen.getByLabelText("Your spouse's age");
        fireEvent.change(field, { target: { value: age } });
        if (how === "Enter") {
          fireEvent.keyDown(field, { key: "Enter" });
          await waitFor(() => expect(onCalculate).toHaveBeenCalledTimes(1));
        } else {
          fireEvent.blur(field);
          expect(
            screen.getByText("Your spouse's age must be at least 14."),
          ).toBeInTheDocument();
          // And on the next return, the age saved wrong still shows.
          fireEvent.click(screen.getByRole("button", { name: "Back" }));
          next();
          expect(
            screen.getByText("Your spouse's age must be at least 14."),
          ).toBeInTheDocument();
        }
        expect(screen.getByLabelText("Your spouse's age")).toHaveValue(Number(age));
      },
    );

    it("keeps a county while moving through the states and back", () => {
      const { last } = renderReview();
      const location = screen.getByRole("combobox", { name: "Where you live" });
      fireEvent.change(location, { target: { value: "NY" } });
      fireEvent.change(screen.getByLabelText("County (optional)"), {
        target: { value: "KINGS_COUNTY_NY" },
      });
      fireEvent.change(location, { target: { value: "NJ" } });
      expect(last().household.county).toBeNull();
      expect(screen.queryByLabelText(/^County/)).not.toBeInTheDocument();
      fireEvent.change(location, { target: { value: "NY" } });
      expect(last().household.county).toBe("KINGS_COUNTY_NY");
      expect(screen.getByLabelText("County (optional)")).toHaveValue("KINGS_COUNTY_NY");
    });

    it("keeps the county field once its county is cleared", () => {
      const form = applySearchParams(
        blankForm(2026),
        "?amount=1000&income=75000&state=CA&county=LOS_ANGELES_COUNTY_CA&year=2026",
      );
      const onChange = vi.fn();
      render(<Harness initial={form} prefilled onChange={onChange} />);
      const county = screen.getByLabelText("County (optional)");
      fireEvent.change(county, { target: { value: "" } });
      expect((onChange.mock.calls.at(-1)?.[0] as FormState).household.county).toBeNull();
      expect(screen.getByLabelText("County (optional)")).toHaveValue("");
    });

    it("keeps each state's cleared county field", () => {
      const form = applySearchParams(
        blankForm(2026),
        "?amount=1000&income=75000&state=CA&county=LOS_ANGELES_COUNTY_CA&year=2026",
      );
      render(<Harness initial={form} prefilled />);
      const location = screen.getByRole("combobox", { name: "Where you live" });
      fireEvent.change(screen.getByLabelText("County (optional)"), { target: { value: "" } });
      fireEvent.change(location, { target: { value: "NY" } });
      fireEvent.change(screen.getByLabelText("County (optional)"), {
        target: { value: "KINGS_COUNTY_NY" },
      });
      fireEvent.change(location, { target: { value: "CA" } });
      expect(screen.getByLabelText("County (optional)")).toHaveValue("");
    });

    it("drops a field's Enter once the review has gone", async () => {
      const { onCalculate } = renderReview();
      const gift = screen.getByRole("spinbutton", { name: "Gift" });
      fireEvent.change(gift, { target: { value: "2000" } });
      fireEvent.keyDown(gift, { key: "Enter" });
      fireEvent.click(screen.getByRole("button", { name: /Edit Gift/ }));
      await act(() => new Promise((r) => setTimeout(r, 20)));
      expect(onCalculate).not.toHaveBeenCalled();
      expect(screen.getByRole("heading", { name: "Your gift" })).toBeInTheDocument();
    });

    it("drops a field's Enter once the review is hidden", async () => {
      // The US form stays mounted, hidden, while the UK calculator shows.
      const form = applySearchParams(
        blankForm(2026),
        "?amount=1000&income=75000&state=TX&year=2026",
      );
      const onCalculate = vi.fn();
      const view = (hidden: boolean) => (
        <div hidden={hidden}>
          <Harness initial={form} prefilled onCalculate={onCalculate} />
        </div>
      );
      const { rerender } = render(view(false));
      const gift = screen.getByRole("spinbutton", { name: "Gift" });
      fireEvent.change(gift, { target: { value: "2000" } });
      fireEvent.keyDown(gift, { key: "Enter" });
      rerender(view(true));
      await act(() => new Promise((r) => setTimeout(r, 20)));
      expect(onCalculate).not.toHaveBeenCalled();
    });

    it("keeps a field's Enter when only the field has gone", async () => {
      const form = applySearchParams(
        blankForm(2026),
        "?amount=1000&income=75000&state=TX&married=1&spouse_age=38&spouse_income=20000&year=2026",
      );
      const onCalculate = vi.fn();
      render(<Harness initial={form} prefilled onCalculate={onCalculate} />);
      const wages = screen.getByLabelText("Your spouse's wages, not counting tips");
      fireEvent.change(wages, { target: { value: "30000" } });
      fireEvent.keyDown(wages, { key: "Enter" });
      fireEvent.change(screen.getByRole("combobox", { name: "Marital status" }), {
        target: { value: "single" },
      });
      expect(wages).not.toBeInTheDocument();
      await waitFor(() => expect(onCalculate).toHaveBeenCalledTimes(1));
    });

    it("changes a share of income in place, within 0% to 100%", () => {
      const form = applySearchParams(blankForm(2026), "?pledge=10&income=150000&state=NY");
      const onChange = vi.fn();
      render(<Harness initial={form} prefilled onChange={onChange} />);
      const share = screen.getByRole("spinbutton", { name: "Gift %" });
      fireEvent.change(share, { target: { value: "150" } });
      fireEvent.blur(share);
      expect((onChange.mock.calls.at(-1)?.[0] as FormState).pledge_percent).toBe(100);
    });

    it("changes wages in place", () => {
      const { last } = renderReview();
      const wages = screen.getByLabelText("Wages and salaries, not counting tips");
      fireEvent.change(wages, { target: { value: "90000" } });
      fireEvent.blur(wages);
      expect(last().household.people[0].employmentIncome).toBe(90_000);
    });

    it("asks a new spouse's age in place, and their wages", () => {
      const { last } = renderReview();
      fireEvent.change(screen.getByRole("combobox", { name: "Marital status" }), {
        target: { value: "married" },
      });
      expect(last().household.maritalStatus).toBe("married");
      expect(screen.getByText("Enter your spouse's age.")).toBeInTheDocument();
      const age = screen.getByLabelText("Your spouse's age");
      fireEvent.change(age, { target: { value: "38" } });
      fireEvent.blur(age);
      expect(last().household.people[1]).toMatchObject({ kind: "adult", age: 38 });
      // The age stays to be changed again once it is valid.
      expect(screen.getByLabelText("Your spouse's age")).toHaveValue(38);
      expect(screen.getByLabelText("Your spouse's wages, not counting tips")).toBeInTheDocument();
      expect(screen.getByLabelText("Your wages, not counting tips")).toHaveValue(75_000);
    });

    it.each(["review", "household step"])(
      "asks a returning spouse's age in place after Married on the review (Single on the %s)",
      (where) => {
        const form = applySearchParams(
          blankForm(2026),
          "?amount=1000&income=75000&state=TX&married=1&spouse_age=38&spouse_income=20000&year=2026",
        );
        render(<Harness initial={form} prefilled />);
        const status = () => screen.getByRole("combobox", { name: "Marital status" });
        // A valid saved age stays in the Ages summary until asked for.
        expect(screen.queryByLabelText("Your spouse's age")).not.toBeInTheDocument();
        if (where === "review") {
          fireEvent.change(status(), { target: { value: "single" } });
        } else {
          fireEvent.click(screen.getByRole("button", { name: "Edit Marital status" }));
          choose("Single");
          next(); // to income
          next(); // to home costs
          next(); // to the review
          expect(
            screen.getByRole("heading", { name: "Review and calculate" }),
          ).toBeInTheDocument();
        }
        expect(status()).toHaveValue("single");
        expect(
          screen.queryByLabelText("Your spouse's wages, not counting tips"),
        ).not.toBeInTheDocument();
        expect(screen.queryByLabelText("Your spouse's age")).not.toBeInTheDocument();
        fireEvent.change(status(), { target: { value: "married" } });
        expect(screen.getByLabelText("Your spouse's age")).toHaveValue(38);
        expect(screen.getByLabelText("Your spouse's wages, not counting tips")).toHaveValue(
          20_000,
        );
      },
    );

    it.each([
      ["Gift", "Your gift"],
      ["Where you live", "Your household"],
      ["Marital status", "Your household"],
      ["Household income", "Your income"],
    ])("still opens the step behind %s for the options not shown", (card, heading) => {
      renderReview();
      fireEvent.click(screen.getByRole("button", { name: `Edit ${card}` }));
      expect(screen.getByRole("heading", { name: heading })).toBeInTheDocument();
    });
  });
});
