import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import Page from "@/app/page";
import { householdParams, reloadOnHouseholdLink, setHouseholdParams } from "../householdAddress";

vi.mock("@/App", () => ({ default: () => null }));

const PATH = "/us/givecalc";
const HOUSEHOLD = "amount=5000&income=77777&state=TX&age=30";
const address = () => window.location.pathname + window.location.search + window.location.hash;
const open = (url: string) => window.history.replaceState(null, "", url);

/** Run the script the page really emits, before the app or Analytics starts. */
function runPageScript() {
  const page = new DOMParser().parseFromString(renderToStaticMarkup(<Page />), "text/html");
  const scripts = page.querySelectorAll("script");
  expect(scripts).toHaveLength(1);
  window.eval(scripts[0].textContent!);
}

afterEach(() => {
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
  open("/");
  householdParams();
});

it.each([
  ["an older link", `?${HOUSEHOLD}`, `#${HOUSEHOLD}`],
  [
    "an older link with campaign tags",
    `?${HOUSEHOLD}&utm_source=newsletter&gclid=abc&msclkid=def`,
    `?utm_source=newsletter&gclid=abc&msclkid=def#${HOUSEHOLD}`,
  ],
  ...["gbraid", "wbraid", "dclid", "fbclid", "_gl"].map((tag) => [
    `an older link with ${tag}`,
    `?${HOUSEHOLD}&${tag}=abc`,
    `?${tag}=abc#${HOUSEHOLD}`,
  ]),
  [
    "an older link with a hyphen in its tag",
    `?${HOUSEHOLD}&utm_source-platform=abc`,
    `?utm_source-platform=abc#${HOUSEHOLD}`,
  ],
  ["an older embedded link", `?embedded=true&${HOUSEHOLD}`, `?embedded=true#${HOUSEHOLD}`],
  ["an older link with an unknown tag", `?${HOUSEHOLD}&mc_cid=1`, `#${HOUSEHOLD}&mc_cid=1`],
  ["an older link to a section", `?${HOUSEHOLD}#questions`, `#${HOUSEHOLD}`],
  ["an older link to a field", `?${HOUSEHOLD}#state`, `#${HOUSEHOLD}`],
  ["an older link with something else after the #", `?${HOUSEHOLD}#ref=email`, `#${HOUSEHOLD}`],
  ...["year=archive", "year=2026-archive", "amount=.pdf", "amount=5,000", "income=-5", "income=ny", "child_ages=4,x", "state=tx1"].map(
    (anchor) => [`an older link with #${anchor}`, `?${HOUSEHOLD}#${anchor}`, `#${HOUSEHOLD}`],
  ),
  ...["amount=%2B500", "income=7.5e4", "mortgage=.5", "child_ages=4,10", "state=ny"].map(
    (answer) => [`a newer link with #${answer}`, `?${HOUSEHOLD}#${answer}`, `#${answer}`],
  ),
  ["an older link with an answer given twice", "?income=&income=75000#state=TX", "#state=TX"],
  ["an older link with an answer inside something else", `?${HOUSEHOLD}#section=faq#income=3`, `#${HOUSEHOLD}`],
  ["a newer link", `#${HOUSEHOLD}`, `#${HOUSEHOLD}`],
  ["a newer link in other spellings", `?${HOUSEHOLD}#?%69ncome=50000`, "#?%69ncome=50000"],
  ["a newer link after an older one", `?${HOUSEHOLD}#state=NY`, "#state=NY"],
  ["a newer link with an unknown tag", `?mc_cid=1#${HOUSEHOLD}`, `?mc_cid=1#${HOUSEHOLD}`],
  ["a section link with an unknown tag", "?mc_cid=1#questions", "?mc_cid=1#questions"],
  ["a page with no household", "", ""],
])("%s ends with its household only after the #", (_label, opened, expected) => {
  open(PATH + opened);
  runPageScript();
  expect(address()).toBe(PATH + expected);
});

it("never shows an older address to Analytics' copy of replaceState", () => {
  open(`${PATH}?${HOUSEHOLD}`);
  const wrapped = vi.spyOn(window.history, "replaceState");
  runPageScript();
  expect(address()).toBe(`${PATH}#${HOUSEHOLD}`);
  expect(wrapped).not.toHaveBeenCalled();
});

it("keeps campaign tags when the household changes or can't be shared", () => {
  open(`${PATH}?utm_source=newsletter`);
  setHouseholdParams(HOUSEHOLD);
  expect(address()).toBe(`${PATH}?utm_source=newsletter#${HOUSEHOLD}`);
  setHouseholdParams("");
  expect(address()).toBe(`${PATH}?utm_source=newsletter`);
  const write = vi.spyOn(History.prototype, "replaceState");
  setHouseholdParams("");
  expect(write).not.toHaveBeenCalled();
});

it("writes the address past Next.js' copy of replaceState, which writes it again later", () => {
  open(PATH);
  const wrapped = vi.spyOn(window.history, "replaceState");
  setHouseholdParams(HOUSEHOLD);
  expect(address()).toBe(`${PATH}#${HOUSEHOLD}`);
  expect(wrapped).not.toHaveBeenCalled();
});

it("reloads for another household link in the same tab, but not for an anchor", () => {
  // jsdom can't reload, so this stands in for the window.
  const location = { hash: "", reload: vi.fn() };
  vi.stubGlobal("window", Object.assign(new EventTarget(), { location, scrollTo: vi.fn() }));
  const stop = reloadOnHouseholdLink();
  const reloadsAfter = (hash: string) => {
    location.hash = hash;
    window.dispatchEvent(new Event("hashchange"));
    return location.reload.mock.calls.length;
  };
  expect(reloadsAfter("#questions")).toBe(0);
  expect(reloadsAfter("#state")).toBe(0);
  expect(reloadsAfter("#section=questions")).toBe(0);
  expect(reloadsAfter("#year=archive")).toBe(0);
  expect(reloadsAfter("#year=2026-archive")).toBe(0);
  expect(reloadsAfter("#amount=.pdf")).toBe(0);
  expect(reloadsAfter("#section=faq#income=3")).toBe(0);
  expect(reloadsAfter(`#${HOUSEHOLD}`)).toBe(1);
  // One answer is still a household.
  expect(reloadsAfter("#state=NY")).toBe(2);
  expect(reloadsAfter("#?%69ncome=50000")).toBe(3);
  expect(reloadsAfter("#amount=%2B500")).toBe(4);
  stop();
  expect(reloadsAfter(`#${HOUSEHOLD}`)).toBe(4);
});

it("leaves the address alone when a calculation ends after Back or another link", () => {
  open(`${PATH}#${HOUSEHOLD}`);
  householdParams();
  for (const left of [PATH, `${PATH}#state=NY`, `${PATH}#amount=%2B500`]) {
    open(left);
    setHouseholdParams("amount=6000&income=88888&state=TX&age=30");
    expect(address()).toBe(left);
  }
});

it("reloads the plain page when Back leaves a household link, but not after the page clears it", () => {
  const reloadsOnBack = () => {
    const location = { hash: "", reload: vi.fn() };
    vi.stubGlobal("window", Object.assign(new EventTarget(), { location, scrollTo: vi.fn() }));
    const stop = reloadOnHouseholdLink();
    window.dispatchEvent(new Event("hashchange"));
    stop();
    vi.unstubAllGlobals();
    return location.reload.mock.calls.length;
  };
  open(`${PATH}#${HOUSEHOLD}`);
  householdParams();
  expect(reloadsOnBack()).toBe(1);
  setHouseholdParams("");
  expect(reloadsOnBack()).toBe(0);
});
