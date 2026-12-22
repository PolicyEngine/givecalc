/**
 * The household goes after the # in the address. Browsers never send that part
 * to a server or to the next page. The ? part, where older links keep the
 * household, goes to both, and Google Analytics records it. Analytics can still
 * read the whole address when someone comes Back to a page the browser kept in
 * memory, so test that before turning Analytics on here.
 */

/**
 * Give this to every form as its action. Analytics also records where a form
 * goes, and a form with no action goes to the full address, # part included.
 */
export const FORM_ACTION = process.env.NEXT_PUBLIC_BASE_PATH || "/";

/**
 * Finds a household in the ? or the # part by the names urlState.ts gives its
 * parameters. A plain anchor, such as #state or #section=questions, has none.
 */
export const HOUSEHOLD =
  /[?#&](amount|pledge|year|state|county|nyc|married|income|spouse_income|age|spouse_age|child_ages|children|mortgage|property_tax|childcare)=/;

/**
 * Move an older link's household after the #. The campaign tags listed here
 * stay, because Analytics needs them, and so does the flag set by pages that
 * embed this app. The page runs this as an inline script before Analytics
 * loads, so it can't use anything outside itself.
 */
export function moveHouseholdOutOfQuery(household: RegExp): void {
  const { search, pathname, hash } = window.location;
  if (!household.test(search)) return;
  const kept = new URLSearchParams();
  const older = new URLSearchParams();
  new URLSearchParams(search).forEach((value, key) => {
    const stays = /^(embedded|utm_\w+|gclid|gbraid|wbraid|dclid|fbclid|msclkid|_gl)$/.test(key);
    (stays ? kept : older).append(key, value);
  });
  // A newer link already has its household after the #.
  const moved = household.test(hash) ? hash : `#${older}`;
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
 * A household this page doesn't know comes from a link just opened in the same
 * tab. It stays, so that the reload below loads it.
 */
export function setHouseholdParams(params: string): void {
  const { pathname, search, hash } = window.location;
  const next = params && `#${params}`;
  // Safari throws after 100 writes in quick succession, so skip needless ones.
  if (next === hash || (HOUSEHOLD.test(hash) && hash !== known)) return;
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
    if (!HOUSEHOLD.test(hash || known)) return;
    window.scrollTo(0, 0);
    window.location.reload();
  };
  window.addEventListener("hashchange", reload);
  return () => window.removeEventListener("hashchange", reload);
}
