/**
 * Run the FAQ's example households through the GiveCalc API and write the
 * answers to src/lib/faqNumbers.json, which the FAQ reads:
 *
 *   bun run faq-numbers  # production, after it deploys this checkout's lock
 *   GIVECALC_API_URL=http://localhost:8000 bun run faq-numbers
 *
 * Each request is the one the calculator sends for that household
 * (src/lib/faqCases.ts). The script takes the model versions from uv.lock.
 * Run it against an API that uses the same lock. For a pending model update,
 * use a local API started with `uv run --locked uvicorn api.main:app`, or
 * take the artifact from CI's FAQ numbers job.
 */
import { readFileSync, writeFileSync } from "node:fs";
import { fileURLToPath } from "node:url";
import { toCalculateRequest } from "../src/lib/household";
import {
  UK_FAQ_CASES,
  US_BUNCHING_CASES,
  US_FAQ_CASES,
  type UKFaqCase,
  type USFaqCase,
} from "../src/lib/faqCases";

const PRODUCTION_API = "https://policyengine--givecalc-fastapi-app.modal.run";
const api = process.env.GIVECALC_API_URL || PRODUCTION_API;
// api.ts reads its URL when it loads.
process.env.NEXT_PUBLIC_API_URL = api;
const { calculateSavings, calculateUKSavings, ukApiRequest } = await import(
  "../src/lib/api"
);

// Bun parses TOML; the frontend's type checker doesn't know Bun's globals.
declare const Bun: { TOML: { parse(text: string): unknown } };

// The models whose versions decide the FAQ's answers. tests/test_faq_numbers.py
// requires the file to record exactly these, at the versions uv.lock pins, so
// any bump of one makes CI ask for a new file.
const MODELS = ["policyengine-us", "policyengine-uk", "policyengine-core"];

function lockedVersions(): Record<string, string> {
  const path = fileURLToPath(new URL("../../uv.lock", import.meta.url));
  const lock = Bun.TOML.parse(readFileSync(path, "utf8")) as {
    package: { name: string; version: string }[];
  };
  const versions = Object.fromEntries(
    lock.package.map((p) => [p.name, p.version]),
  );
  return Object.fromEntries(
    MODELS.map((name) => {
      if (!versions[name]) throw new Error(`uv.lock does not pin ${name}`);
      return [name, versions[name]];
    }),
  );
}

const models = lockedVersions();

// A cold API container takes about a minute; wake it before timing out.
await fetch(`${api}/api/health`, { signal: AbortSignal.timeout(300_000) });

const us: Record<string, unknown> = {};
for (const name of Object.keys(US_FAQ_CASES) as USFaqCase[]) {
  const request = {
    ...toCalculateRequest(US_FAQ_CASES[name]),
    ...(US_BUNCHING_CASES.has(name) ? { bunching: true } : {}),
  };
  const response = await calculateSavings(request);
  us[name] = { request, response };
  console.log(`${name}: ${JSON.stringify(response)}`);
}

const uk: Record<string, unknown> = {};
for (const name of Object.keys(UK_FAQ_CASES) as UKFaqCase[]) {
  const request = ukApiRequest(UK_FAQ_CASES[name]);
  const response = await calculateUKSavings(request);
  uk[name] = { request, response };
  console.log(`${name}: ${JSON.stringify(response)}`);
}

const out = fileURLToPath(new URL("../src/lib/faqNumbers.json", import.meta.url));
const numbers = {
  api,
  generated: new Date().toISOString().slice(0, 10),
  models,
  us,
  uk,
};
writeFileSync(out, `${JSON.stringify(numbers, null, 2)}\n`);
console.log(`Wrote ${out}`);
