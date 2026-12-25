/**
 * The household goes after the # in the address. Browsers never send that part
 * to a server or to the next page. The ? part, where older links keep the
 * household, goes to both, and Google Analytics records it. Analytics can still
 * read the whole address when someone comes Back to a page the browser kept in
 * memory, so test that before turning Analytics on here.
 */

/**
 * Give this to every calculator form as its action. Analytics also records
 * where a form goes, and a form with no action goes to the full address, # part
 * included. The newsletter form has its own address, at Mailchimp.
 */
export const FORM_ACTION = process.env.NEXT_PUBLIC_BASE_PATH || "/";

/** The names urlState.ts gives a household's answers in the address. */
export const HOUSEHOLD = [
  "amount", "pledge", "year", "state", "county", "nyc", "married", "income", "spouse_income",
  "age", "spouse_age", "child_ages", "children", "mortgage", "property_tax", "childcare",
];

/**
 * Whether a # part has a household: a two-letter state, or a number that
 * urlState.ts would read, under one of the names. A # part with neither, such
 * as #state or #year=2026-archive, is an ordinary anchor. The page's inline
 * script uses this too, so it can't use anything outside itself.
 */
export function hasHousehold(hash: string, names: string[]): boolean {
  const params = new URLSearchParams(hash.slice(1));
  return names.some((name) => {
    const value = params.get(name) ?? "";
    if (name === "state") return /^[a-z]{2}$/i.test(value);
    const numbers = name === "child_ages" ? value.split(",") : [value];
    return numbers.every((text) => text.trim() && Number.isFinite(Number(text)) && Number(text) >= 0);
  });
}

/**
 * Move an older link's household after the #. The campaign tags listed here
 * stay, because Analytics needs them, and so does the flag set by pages that
 * embed this app. The page runs this as an inline script before Analytics
 * loads, so it can't use anything outside itself: give it HOUSEHOLD and
 * hasHousehold.
 */
export function moveHouseholdOutOfQuery(
  names: string[],
  isHousehold: typeof hasHousehold,
): void {
  const { search, pathname, hash } = window.location;
  const older = new URLSearchParams(search);
  // Move anything under an answer's name, even if the app can't read it.
  if (!names.some((name) => older.getAll(name).some(Boolean))) return;
  const kept = new URLSearchParams();
  const moving = new URLSearchParams();
  older.forEach((value, key) => {
    const stays = /^(utm_.*|embedded|gclid|gbraid|wbraid|dclid|fbclid|msclkid|_gl)$/.test(key);
    (stays ? kept : moving).append(key, value);
  });
  // A newer link already has its household after the #.
  const moved = isHousehold(hash, names) ? hash : `#${moving}`;
  const query = kept.toString();
  // Analytics can wrap history.replaceState, which would show it the old address.
  window.History.prototype.replaceState.call(
    window.history,
    window.history.state,
    "",
    `${pathname}${query && `?${query}`}${moved}`,
  );
}

/** The # part this page last read or wrote. */
let known = "";

/** The household in the address, if there is one. */
export function householdParams(): string {
  known = window.location.hash;
  return known.slice(1);
}

/**
 * Put a household in the address, or take it out if there is none to share.
 * If the address has a household this page doesn't know, a link to it has just
 * opened in the same tab. If it has lost the one this page knows, the visitor
 * has just gone Back to the plain page. Either address stays, so that the
 * reload below loads it.
 */
export function setHouseholdParams(params: string): void {
  const { pathname, search, hash } = window.location;
  const next = params && `#${params}`;
  // Safari throws after 100 writes in quick succession, so skip needless ones.
  if (next === hash || (hash !== known && hasHousehold(hash || known, HOUSEHOLD))) return;
  // Next.js wraps history.replaceState and repeats each write a moment later,
  // which could undo a link opened in between.
  window.History.prototype.replaceState.call(
    window.history,
    window.history.state,
    "",
    `${pathname}${search}${next}`,
  );
  known = next;
}

/**
 * Load the household when a link to one opens in the same tab, and the plain
 * page when Back leaves one. Only the part after the # changes then, so the
 * browser doesn't load the page again itself.
 */
export function reloadOnHouseholdLink(): () => void {
  const reload = () => {
    const { hash } = window.location;
    if (!hasHousehold(hash || known, HOUSEHOLD)) return;
    window.scrollTo(0, 0);
    window.location.reload();
  };
  window.addEventListener("hashchange", reload);
  return () => window.removeEventListener("hashchange", reload);
}
