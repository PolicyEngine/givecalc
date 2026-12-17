import {
  addPerson,
  getAdults,
  getCountiesByState,
  getDependents,
  removePerson,
  updatePerson,
  type USHouseholdDraft,
} from "policyengine-household-wizard/us-household";
import {
  COUNTY_HINTS,
  COUNTY_REQUIRED_STATES,
  DEFAULT_COUNTY_HINT,
  changeMaritalStatus,
  changeState,
  orderPeople,
} from "../../lib/household";
import type { FormState, StateInfo } from "../../lib/types";
import type { FieldErrors } from "../InputForm";
import { Choice, NumberField, SelectField } from "./fields";

const MAX_DEPENDENTS = 10;

interface Props {
  form: FormState;
  setForm: (form: FormState) => void;
  states: StateInfo[];
  errors: FieldErrors;
}

export default function HouseholdStep({ form, setForm, states, errors }: Props) {
  const draft = form.household;
  const setDraft = (household: USHouseholdDraft) =>
    setForm({ ...form, household: orderPeople(household) });
  const [head, spouse] = getAdults(draft);
  const dependents = getDependents(draft);
  const state = draft.state ?? "";
  const counties = getCountiesByState(draft.state);
  const countyRequired = COUNTY_REQUIRED_STATES.has(state);
  const ageError = (personId: string) =>
    errors[`people[${draft.people.findIndex((p) => p.id === personId)}].age`];

  return (
    <div className="space-y-5">
      <SelectField
        id="state"
        label="State"
        value={state}
        error={errors.state}
        onChange={(next) => setDraft(changeState(draft, next || null))}
      >
        <option value="">Select a state...</option>
        {states.map((option) => (
          <option key={option.code} value={option.code}>
            {option.name}
          </option>
        ))}
      </SelectField>

      {counties.length > 0 && (
        <SelectField
          id="county"
          label={countyRequired ? "County" : "County (optional)"}
          value={draft.county ?? ""}
          error={errors.county}
          onChange={(county) => setDraft({ ...draft, county: county || null })}
          hint={COUNTY_HINTS[state] ?? DEFAULT_COUNTY_HINT}
        >
          <option value="">{countyRequired ? "Select a county..." : "Not specified"}</option>
          {counties.map((county) => (
            <option key={county.code} value={county.code}>
              {county.name}
            </option>
          ))}
        </SelectField>
      )}

      <Choice
        label="Marital status"
        value={draft.maritalStatus}
        error={errors.maritalStatus}
        options={[
          { value: "single", title: "Single" },
          { value: "married", title: "Married" },
        ]}
        onChange={(status) => setDraft(changeMaritalStatus(draft, status))}
      />

      <div className="grid grid-cols-2 gap-3">
        {head && (
          <NumberField
            id="age-you"
            label="Your age"
            value={head.age}
            error={ageError(head.id)}
            onChange={(age) =>
              setDraft(updatePerson(draft, head.id, { age: age ?? null }))
            }
            max={120}
          />
        )}
        {spouse && (
          <NumberField
            id="age-spouse"
            label="Your spouse's age"
            value={spouse.age}
            error={ageError(spouse.id)}
            onChange={(age) =>
              setDraft(updatePerson(draft, spouse.id, { age: age ?? null }))
            }
            max={120}
          />
        )}
      </div>

      <div>
        <p id="dependents-label" className="block text-sm font-medium text-gray-700 mb-1">
          Children and other dependents
        </p>
        <div
          role="group"
          aria-labelledby="dependents-label"
          aria-describedby="dependents-hint"
          className="flex items-center gap-3"
        >
          <button
            type="button"
            onClick={() =>
              setDraft(removePerson(draft, dependents[dependents.length - 1].id))
            }
            disabled={dependents.length === 0}
            aria-label="Remove a dependent"
            className="w-9 h-9 rounded-md border border-gray-300 text-lg text-gray-700 hover:bg-gray-50 disabled:opacity-40"
          >
            −
          </button>
          <output aria-live="polite" className="min-w-6 text-center text-base font-medium">
            {dependents.length}
          </output>
          <button
            type="button"
            onClick={() => setDraft(addPerson(draft, "dependent"))}
            disabled={dependents.length >= MAX_DEPENDENTS}
            aria-label="Add a dependent"
            className="w-9 h-9 rounded-md border border-gray-300 text-lg text-gray-700 hover:bg-gray-50 disabled:opacity-40"
          >
            +
          </button>
        </div>
        <p id="dependents-hint" className="text-xs text-gray-500 mt-1">
          People you claim on your tax return.
        </p>
      </div>
      {dependents.length > 0 && (
        <div className="grid grid-cols-2 gap-3">
          {dependents.map((dependent, index) => (
            <NumberField
              key={dependent.id}
              id={`age-${dependent.id}`}
              label={`Age of dependent ${index + 1}`}
              value={dependent.age}
              error={ageError(dependent.id)}
              onChange={(age) =>
                setDraft(updatePerson(draft, dependent.id, { age: age ?? null }))
              }
              max={120}
            />
          ))}
        </div>
      )}
    </div>
  );
}
