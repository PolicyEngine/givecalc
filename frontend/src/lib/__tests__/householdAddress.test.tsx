import { renderToStaticMarkup } from "react-dom/server";
import { afterEach, expect, it, vi } from "vitest";
import Page from "@/app/page";
import { reloadOnHouseholdLink, setHouseholdParams } from "../householdAddress";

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
  vi.restoreAllMocks();
  open("/");
});

it.each([
  ["an older link", `?${HOUSEHOLD}`, `#${HOUSEHOLD}`],
  [
    "an older link with campaign tags",
    `?${HOUSEHOLD}&utm_source=newsletter&gclid=abc`,
    `?utm_source=newsletter&gclid=abc#${HOUSEHOLD}`,
  ],
  ["an older embedded link", `?embedded=true&${HOUSEHOLD}`, `?embedded=true#${HOUSEHOLD}`],
  ["an older link to a section", `?${HOUSEHOLD}#questions`, `#${HOUSEHOLD}`],
  ["a newer link", `#${HOUSEHOLD}`, `#${HOUSEHOLD}`],
  ["a newer link with an unknown tag", `?mc_cid=1#${HOUSEHOLD}`, `#${HOUSEHOLD}`],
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
});

it("reloads for another household link in the same tab, but not for a section", async () => {
  open(`${PATH}#${HOUSEHOLD}`);
  // jsdom can't reload, so check the step just before it.
  const beforeReload = vi.spyOn(window, "scrollTo").mockImplementation(() => undefined);
  vi.spyOn(console, "error").mockImplementation(() => undefined);
  const stop = reloadOnHouseholdLink();
  const go = async (hash: string) => {
    const changed = new Promise((resolve) =>
      window.addEventListener("hashchange", resolve, { once: true }),
    );
    window.location.hash = hash;
    await changed;
  };
  await go("questions");
  expect(beforeReload).not.toHaveBeenCalled();
  await go(HOUSEHOLD);
  expect(beforeReload).toHaveBeenCalledTimes(1);
  stop();
});
