import { useId, useRef, useState, type KeyboardEvent, type ReactNode } from "react";
import {
  WizardReviewList,
  type WizardReviewItem,
} from "policyengine-household-wizard/primitives";
import {
  getAdults,
  getCountiesByState,
  getDependents,
  getTippedOccupation,
  updatePerson,
} from "policyengine-household-wizard/us-household";
import { formatCurrency } from "../../lib/format";
import {
  COUNTY_HINTS,
  COUNTY_REQUIRED_STATES,
  PLEDGE_INCOME_FIELDS,
  changeMaritalStatus,
  changeState,
  firstAdult,
  giftAmount,
  householdIncome,
  issuesByStep,
  type StepId,
} from "../../lib/household";
import type { FormState, StateInfo } from "../../lib/types";

/** A change to the form, applied to its latest answers. */
export type FormChange = (form: FormState) => FormState;

interface Props {
  form: FormState;
  states: StateInfo[];
  /** Opens a question's step. */
  onEdit: (step: StepId) => void;
  /** Changes an answer in the review itself. */
  onChange: (change: FormChange) => void;
}

function list(parts: string[]): string {
  if (parts.length <= 1) return parts.join("");
  return `${parts.slice(0, -1).join(", ")} and ${parts[parts.length - 1]}`;
}

// 16px text, as in the steps' fields: phones zoom in on smaller fields.
const CONTROL_CLASS =
  "w-full py-1.5 border rounded-md shadow-sm text-base font-normal text-gray-900 bg-white focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500";

function controlBorder(error?: string) {
  return error ? "border-red-400" : "border-gray-300";
}

/** Error and hint lines under a control, and the ids that describe it. */
function useNotes(error?: string, hint?: ReactNode) {
  const id = useId();
  const errorId = `${id}-error`;
  const hintId = `${id}-hint`;
  const describedBy =
    [error ? errorId : null, hint ? hintId : null].filter(Boolean).join(" ") ||
    undefined;
  const notes = (
    <>
      {error && (
        <span id={errorId} className="block text-xs font-normal text-red-700 mt-1">
          {error}
        </span>
      )}
      {hint && (
        <span id={hintId} className="block text-xs font-normal text-gray-500 mt-1">
          {hint}
        </span>
      )}
    </>
  );
  return { describedBy, notes };
}

/** A small visible label for a second control in a card. */
function ControlLabel({ htmlFor, children }: { htmlFor: string; children: ReactNode }) {
  return (
    <label
      htmlFor={htmlFor}
      className="block text-xs font-medium text-gray-600 mt-2 mb-1"
    >
      {children}
    </label>
  );
}

interface AmountProps {
  value: number | null | undefined;
  /** Called once the user leaves the field or presses Enter. */
  onCommit: (value: number | undefined) => void;
  /**
   * A visible label; without one, `labelledBy` names the field, followed by
   * the suffix, so a percent reads as one.
   */
  label?: string;
  labelledBy?: string;
  error?: string;
  hint?: ReactNode;
  /** The hint while the field holds a number not yet applied. */
  pendingHint?: ReactNode;
  money?: boolean;
  suffix?: string;
  max?: number;
  step?: number;
}

function parseAmount(text: string): number | undefined {
  if (text.trim() === "") return undefined;
  const parsed = Number(text);
  return Number.isFinite(parsed) ? parsed : undefined;
}

/**
 * A number that changes the form when the user leaves the field or presses
 * Enter, so a result is never recalculated for half-typed digits. Enter
 * also submits the form, as in the steps' fields, which calculates. Escape
 * puts back the saved answer, as does leaving text the browser cannot read
 * as a number (75000e), which it reports as empty.
 *
 * While text is typed, a note inside the field's box says what to do with
 * it. Inside the box, the note takes no line of its own, so nothing below
 * moves when it goes: a click elsewhere leaves the field, and a button that
 * moved from under the pointer would miss that click.
 */
function Amount({
  value,
  onCommit,
  label,
  labelledBy,
  error,
  hint,
  pendingHint,
  money = false,
  suffix,
  max,
  step,
}: AmountProps) {
  const id = useId();
  const suffixId = `${id}-suffix`;
  const pendingId = `${id}-pending`;
  // What the user is typing; null shows the saved answer.
  const [text, setText] = useState<string | null>(null);
  // Whether the browser cannot read the typed text as a number.
  const [unreadable, setUnreadable] = useState(false);
  const saved = value ?? undefined;
  const changed = text !== null && parseAmount(text) !== saved;
  // Phone number pads have no Enter key, so "Press Enter" shows only with
  // a mouse; leaving the field applies the number on a phone.
  const pending = unreadable
    ? {
        label: "Not a number",
        description: "Not a number. Leaving the field puts back the last answer.",
        shown: "inline text-red-700",
        room: suffix ? "pr-28" : "pr-24",
      }
    : changed
      ? {
          label: "Press Enter",
          description: "Press Enter or leave the field to apply this number.",
          shown: "hidden pointer-fine:inline text-gray-500",
          room: suffix ? "pr-7 pointer-fine:pr-28" : "pr-2.5 pointer-fine:pr-24",
        }
      : null;
  const { describedBy, notes } = useNotes(
    error,
    pending && pendingHint !== undefined ? pendingHint : hint,
  );
  const commit = (input: HTMLInputElement) => {
    const unreadableText = input.validity.badInput;
    setUnreadable(false);
    // The browser keeps unreadable text on screen while reporting the field
    // as empty, so clear it: the saved answer shows instead.
    if (unreadableText) input.value = "";
    if (text === null) return;
    setText(null);
    if (changed && !unreadableText) onCommit(parseAmount(text));
  };
  const onKeyDown = (event: KeyboardEvent<HTMLInputElement>) => {
    if (event.key === "Enter") {
      event.preventDefault();
      const input = event.currentTarget;
      // Unreadable text stays for the user to fix.
      if (input.validity.badInput) return;
      // Submitting now would calculate the saved answer: apply the typed
      // one first, then submit once it has rendered, unless the review has
      // gone by then (Back, Edit, or the other country). The review, not
      // the field, decides, as a field may change with its own answer.
      const form = input.form;
      const review = input.closest(".givecalc-review");
      commit(input);
      setTimeout(() => {
        if (review?.isConnected && !review.closest("[hidden]")) {
          form?.requestSubmit();
        }
      });
    } else if (event.key === "Escape") {
      if (event.currentTarget.validity.badInput) event.currentTarget.value = "";
      setText(null);
      setUnreadable(false);
    }
  };
  return (
    <>
      {label && <ControlLabel htmlFor={id}>{label}</ControlLabel>}
      <span className="relative block">
        {money && (
          <span className="absolute left-2.5 top-1/2 -translate-y-1/2 font-normal text-gray-500">
            $
          </span>
        )}
        <input
          id={id}
          type="number"
          inputMode={money || suffix ? "decimal" : "numeric"}
          value={text ?? (saved === undefined ? "" : String(saved))}
          onChange={(event) => {
            setText(event.target.value);
            setUnreadable(event.target.validity.badInput);
          }}
          // Text the browser reads as empty in a field that was already
          // empty (e, or -) changes no value, so React sends no onChange.
          onInput={(event) => setUnreadable(event.currentTarget.validity.badInput)}
          onBlur={(event) => commit(event.currentTarget)}
          onKeyDown={onKeyDown}
          min={0}
          max={max}
          step={step ?? (money ? 100 : 1)}
          aria-labelledby={
            label
              ? undefined
              : [labelledBy, suffix ? suffixId : null].filter(Boolean).join(" ") ||
                undefined
          }
          aria-invalid={error ? true : undefined}
          aria-describedby={
            [describedBy, pending ? pendingId : null].filter(Boolean).join(" ") ||
            undefined
          }
          className={`${CONTROL_CLASS} ${controlBorder(error)} ${
            money ? "pl-6" : "pl-2.5"
          } ${pending?.room ?? (suffix ? "pr-7" : "pr-2.5")}`}
        />
        {pending && (
          <>
            <span id={pendingId} className="sr-only">
              {pending.description}
            </span>
            <span
              aria-hidden="true"
              className={`pointer-events-none absolute ${
                suffix ? "right-7" : "right-2.5"
              } top-1/2 -translate-y-1/2 text-xs font-normal ${pending.shown}`}
            >
              {pending.label}
            </span>
          </>
        )}
        {suffix && (
          <span
            id={suffixId}
            className="absolute right-2.5 top-1/2 -translate-y-1/2 font-normal text-gray-500"
          >
            {suffix}
          </span>
        )}
      </span>
      {notes}
    </>
  );
}

type Errors = Readonly<Record<string, string>>;

interface ControlProps {
  form: FormState;
  onChange: (change: FormChange) => void;
  /** The id of the card's label, which names its first control. */
  labelId: string;
  errors: Errors;
}

function GiftControl({ form, onChange, labelId, errors }: ControlProps) {
  if (form.mode === "pledge") {
    const hasIncome = householdIncome(form.household) > 0;
    return (
      <Amount
        labelledBy={labelId}
        value={form.pledge_percent}
        onCommit={(value) =>
          onChange((latest) => ({
            ...latest,
            pledge_percent: Math.max(0, Math.min(100, value ?? 0)),
          }))
        }
        suffix="%"
        max={100}
        error={errors.gift}
        hint={
          hasIncome
            ? `${formatCurrency(giftAmount(form))} on the income you entered`
            : undefined
        }
        // The figure is for the saved share until the typed one is applied.
        // Shorter than the hint, so it never adds a line that would move
        // Calculate when the field is left.
        pendingHint={
          hasIncome
            ? `${formatCurrency(giftAmount(form))} for the saved ${form.pledge_percent}%`
            : undefined
        }
      />
    );
  }
  return (
    <Amount
      labelledBy={labelId}
      value={form.donation_amount || undefined}
      onCommit={(value) =>
        onChange((latest) => ({ ...latest, donation_amount: Math.max(0, value ?? 0) }))
      }
      money
      error={errors.gift}
    />
  );
}

function LocationControl({
  form,
  onChange,
  labelId,
  errors,
  states,
}: ControlProps & { states: StateInfo[] }) {
  const countyId = useId();
  const draft = form.household;
  const state = draft.state ?? "";
  const counties = getCountiesByState(draft.state);
  const countyRequired = COUNTY_REQUIRED_STATES.has(state);
  // The county chosen in each state, so moving through the states with the
  // arrow keys and back does not lose it.
  const countyByState = useRef<Record<string, string | null>>(
    draft.state && draft.county ? { [draft.state]: draft.county } : {},
  );
  // The states whose county was changed here, so the county stays, with
  // focus in it, once it is set back to "Not specified".
  const [countyChangedIn, setCountyChangedIn] = useState<ReadonlySet<string>>(
    () => new Set(),
  );
  // The county shows where it changes the tax, or where one was chosen.
  const showCounty =
    counties.length > 0 &&
    (COUNTY_HINTS[state] !== undefined ||
      Boolean(draft.county) ||
      countyChangedIn.has(state));
  const stateNotes = useNotes(errors.state);
  const countyNotes = useNotes(errors.county, COUNTY_HINTS[state]);
  return (
    <>
      <select
        aria-labelledby={labelId}
        value={state}
        onChange={(event) => {
          const next = event.target.value || null;
          const remembered = next ? (countyByState.current[next] ?? null) : null;
          onChange((latest) => {
            const household = changeState(latest.household, next);
            return {
              ...latest,
              household:
                household.county === null && remembered
                  ? { ...household, county: remembered }
                  : household,
            };
          });
        }}
        aria-invalid={errors.state ? true : undefined}
        aria-describedby={stateNotes.describedBy}
        className={`${CONTROL_CLASS} ${controlBorder(errors.state)} px-2`}
      >
        <option value="">Select a state...</option>
        {states.map((option) => (
          <option key={option.code} value={option.code}>
            {option.name}
          </option>
        ))}
      </select>
      {stateNotes.notes}
      {showCounty && (
        <>
          <ControlLabel htmlFor={countyId}>
            {countyRequired ? "County" : "County (optional)"}
          </ControlLabel>
          <select
            id={countyId}
            value={draft.county ?? ""}
            onChange={(event) => {
              const county = event.target.value || null;
              const changedState = draft.state;
              if (changedState) {
                countyByState.current[changedState] = county;
                setCountyChangedIn((states) => new Set(states).add(changedState));
              }
              onChange((latest) => ({
                ...latest,
                household: { ...latest.household, county },
              }));
            }}
            aria-invalid={errors.county ? true : undefined}
            aria-describedby={countyNotes.describedBy}
            className={`${CONTROL_CLASS} ${controlBorder(errors.county)} px-2`}
          >
            <option value="">{countyRequired ? "Select a county..." : "Not specified"}</option>
            {counties.map((county) => (
              <option key={county.code} value={county.code}>
                {county.name}
              </option>
            ))}
          </select>
          {countyNotes.notes}
        </>
      )}
    </>
  );
}

function MaritalControl({ form, onChange, labelId, errors }: ControlProps) {
  const draft = form.household;
  const spouse = getAdults(draft)[1];
  const spouseAgePath = spouse
    ? `people[${draft.people.findIndex((person) => person.id === spouse.id)}].age`
    : "";
  // The spouse's age shows while it is missing or wrong, or once Married
  // is chosen here, and then until the review closes, so it does not
  // vanish, with focus in it, as soon as it is fixed.
  const [askedSpouseAge, setAskedSpouseAge] = useState(false);
  const showSpouseAge =
    spouse !== undefined &&
    (askedSpouseAge || spouse.age === null || errors[spouseAgePath] !== undefined);
  if (showSpouseAge && !askedSpouseAge) setAskedSpouseAge(true);
  const { describedBy, notes } = useNotes(errors.maritalStatus);
  return (
    <>
      <select
        aria-labelledby={labelId}
        value={draft.maritalStatus ?? ""}
        onChange={(event) => {
          const status = event.target.value;
          if (status !== "single" && status !== "married") return;
          // Married brings back a spouse's saved answers: ask their age
          // here too, so it can be changed without the household step.
          if (status === "married") setAskedSpouseAge(true);
          onChange((latest) => ({
            ...latest,
            household: changeMaritalStatus(latest.household, status),
          }));
        }}
        aria-invalid={errors.maritalStatus ? true : undefined}
        aria-describedby={describedBy}
        className={`${CONTROL_CLASS} ${controlBorder(errors.maritalStatus)} px-2`}
      >
        {!draft.maritalStatus && <option value="">Select...</option>}
        <option value="single">Single</option>
        <option value="married">Married</option>
      </select>
      {notes}
      {spouse && showSpouseAge && (
        <Amount
          label="Your spouse's age"
          value={spouse.age}
          onCommit={(age) =>
            onChange((latest) => ({
              ...latest,
              household: updatePerson(latest.household, spouse.id, { age: age ?? null }),
            }))
          }
          max={120}
          error={errors[spouseAgePath]}
        />
      )}
    </>
  );
}

function IncomeControl({ form, onChange, labelId, errors }: ControlProps) {
  const draft = form.household;
  const [head, spouse] = getAdults(draft);
  const otherIncome = draft.people.some((person) =>
    PLEDGE_INCOME_FIELDS.some(
      (field) => field !== "employmentIncome" && Boolean(person[field]),
    ),
  );
  const path = (id: string) =>
    `people[${draft.people.findIndex((person) => person.id === id)}].employmentIncome`;
  const wages = (personId: string, label: string | undefined, error?: string) => {
    const person = draft.people.find((p) => p.id === personId);
    return (
      <Amount
        key={personId}
        label={label}
        labelledBy={labelId}
        value={person?.employmentIncome}
        onCommit={(employmentIncome) =>
          onChange((latest) => ({
            ...latest,
            household: updatePerson(latest.household, personId, { employmentIncome }),
          }))
        }
        money
        step={1000}
        error={error}
      />
    );
  };
  if (!head) return null;
  return (
    <>
      {wages(
        head.id,
        spouse ? "Your wages, not counting tips" : "Wages and salaries, not counting tips",
        errors[path(head.id)] ?? errors.income,
      )}
      {spouse &&
        wages(spouse.id, "Your spouse's wages, not counting tips", errors[path(spouse.id)])}
      {otherIncome && (
        <span className="block text-xs font-normal text-gray-500 mt-1">
          {formatCurrency(householdIncome(draft))} with tips, self-employment and
          investment income
        </span>
      )}
    </>
  );
}

/** A card's label with a link to its question, for the options not shown. */
function EditableLabel({
  id,
  label,
  onEdit,
}: {
  id: string;
  label: string;
  onEdit: () => void;
}) {
  return (
    <span className="flex items-baseline justify-between gap-2">
      <span id={id}>{label}</span>
      <button
        type="button"
        onClick={onEdit}
        aria-label={`Edit ${label}`}
        className="-mx-1 -my-0.5 px-1 py-0.5 rounded-sm normal-case tracking-normal text-xs font-medium text-primary-600 hover:text-primary-700 hover:underline focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500"
      >
        Edit
      </button>
    </span>
  );
}

/**
 * Every answer. The gift, location, marital status and wages change in the
 * review itself; each other answer is a button back to its question.
 */
export default function ReviewStep({ form, states, onEdit, onChange }: Props) {
  const baseId = useId();
  const draft = form.household;
  const [head, spouse] = getAdults(draft);
  const dependents = getDependents(draft);
  const holder = firstAdult(draft);
  const tipped = getAdults(draft).filter((person) => person.tipIncome);
  const homeCosts = (form.hasHomeCosts === false ? [] : [
    holder?.mortgageInterest
      ? `${formatCurrency(holder.mortgageInterest)} mortgage interest`
      : null,
    holder?.realEstateTaxes
      ? `${formatCurrency(holder.realEstateTaxes)} property tax`
      : null,
  ]).filter((part): part is string => part !== null);
  const errors: Errors = Object.fromEntries(
    Object.values(issuesByStep(form))
      .flatMap((step) => step.errors)
      .map((issue) => [issue.path, issue.message]),
  );

  /** A card whose answer changes in place. */
  const inline = (
    id: string,
    step: StepId,
    label: string,
    control: (labelId: string) => ReactNode,
  ): WizardReviewItem => {
    const labelId = `${baseId}-${id}-label`;
    return {
      id,
      label: <EditableLabel id={labelId} label={label} onEdit={() => onEdit(step)} />,
      value: <span className="block">{control(labelId)}</span>,
    };
  };
  const linked = (
    item: Omit<WizardReviewItem, "onEdit">,
    step: StepId,
  ): WizardReviewItem => ({ ...item, onEdit: () => onEdit(step) });
  const controlProps = { form, onChange, errors };

  const items: WizardReviewItem[] = [
    inline("gift", "gift", "Gift", (labelId) => (
      <GiftControl {...controlProps} labelId={labelId} />
    )),
    linked({ id: "year", label: "Year you give", value: String(draft.year) }, "gift"),
    inline("location", "household", "Where you live", (labelId) => (
      <LocationControl {...controlProps} labelId={labelId} states={states} />
    )),
    inline("marital", "household", "Marital status", (labelId) => (
      <MaritalControl {...controlProps} labelId={labelId} />
    )),
    linked(
      {
        id: "ages",
        label: spouse ? "Ages" : "Age",
        value: [head, spouse]
          .filter(Boolean)
          .map((person) => (person?.age ?? "?").toString())
          .join(" and "),
      },
      "household",
    ),
    linked(
      {
        id: "dependents",
        label: "Dependents",
        value:
          dependents.length === 0
            ? "None"
            : `${dependents.length}, aged ${list(dependents.map((d) => String(d.age ?? "?")))}`,
      },
      "household",
    ),
    inline("income", "income", "Household income", (labelId) => (
      <IncomeControl {...controlProps} labelId={labelId} />
    )),
    ...tipped.map((person) => {
      const occupation =
        person.tippedOccupationCode === undefined
          ? "occupation not given"
          : person.tippedOccupationCode === 0
            ? "not a listed occupation"
            : getTippedOccupation(person.tippedOccupationCode)?.label ?? "";
      return linked(
        {
          id: `tips-${person.id}`,
          label: person === head ? "Your tips" : "Your spouse's tips",
          value: `${formatCurrency(person.tipIncome ?? 0)}, ${occupation.toLowerCase()}`,
        },
        "income",
      );
    }),
    linked(
      {
        id: "home",
        label: "Home costs",
        value:
          homeCosts.length > 0
            ? list(homeCosts)
            : form.hasHomeCosts === false
              ? "None"
              : form.hasHomeCosts
                ? "None entered"
                : "",
        missing: form.hasHomeCosts === null,
      },
      "home",
    ),
    linked(
      {
        id: "childcare",
        label: "Childcare costs",
        value: draft.childcareExpenses ? formatCurrency(draft.childcareExpenses) : "None",
      },
      "home",
    ),
  ];
  return <WizardReviewList className="givecalc-review" items={items} />;
}
