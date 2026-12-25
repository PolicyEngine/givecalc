'use client';

/**
 * GiveCalc - Charitable Donation Tax Calculator
 * Powered by PolicyEngine
 */

import { useState, useRef, useCallback, useEffect } from "react";
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import Header from "./components/Header";
import InputForm from "./components/InputForm";
import UKInputForm from "./components/UKInputForm";
import NewsletterSignup from "./components/NewsletterSignup";
import Results from "./components/Results";
import TaxInfo from "./components/TaxInfo";
import Faq from "./components/faq/Faq";
import {
  useStates,
  useCalculateDonation,
  useCalculateSavings,
  useCalculateUKDonation,
  useCalculateUKSavings,
  useBunching,
} from "./hooks/useCalculation";
import type {
  CalculateRequest,
  Country,
  FormState,
  Headline,
  UKFormState,
  CalculateResponse,
  UKCalculateResponse,
  UKSavingsResponse,
} from "./lib/types";
import { DEFAULT_FORM_STATE, DEFAULT_UK_FORM_STATE } from "./lib/types";
import { isReadyToCalculate, toCalculateRequest } from "./lib/household";
import {
  applySearchParams,
  isShareable,
  toSearchParams,
} from "./lib/urlState";
import {
  HOUSEHOLD,
  hasHousehold,
  householdParams,
  moveHouseholdOutOfQuery,
  reloadOnHouseholdLink,
  setHouseholdParams,
} from "./lib/householdAddress";
import { fetchHeadlineFirst, type FullStatus } from "./lib/headlineFirst";

/**
 * A result together with the inputs that produced it. The headline
 * (/api/savings) arrives first; the curve and marginal rate
 * (/api/calculate) follow, so `result` is null until then.
 */
interface USPublished {
  headline: Headline;
  result: CalculateResponse | null;
  request: CalculateRequest;
  form: FormState;
}
interface UKPublished {
  headline: Headline;
  result: UKCalculateResponse | null;
  form: UKFormState;
}

// Cache for calculation results, with where each form's headline and curve
// stand.
type CacheEntry = {
  headline?: Headline;
  headlineStatus?: FullStatus;
  result?: CalculateResponse;
  curveStatus?: FullStatus;
  ukHeadline?: Headline;
  ukResult?: UKCalculateResponse;
  ukCurveStatus?: FullStatus;
};
type ResultCache = Map<string, CacheEntry>;

/**
 * Whether a cached US headline can show on its own: its curve is in, on the
 * way, or failed. An answer passed over before its headline arrived has no
 * curve status, since its curve was never asked for; it shows once it is.
 */
function showable(entry: CacheEntry | undefined): boolean {
  return Boolean(entry?.headline && (entry.result || entry.curveStatus));
}

function ukHeadlineFrom(savings: UKSavingsResponse): Headline {
  return {
    donation_amount: savings.gift_aid,
    baseline_net_tax: savings.baseline_net_tax,
    net_tax_at_donation: savings.net_tax_at_donation,
    tax_savings: savings.tax_savings,
    baseline_net_income: savings.baseline_net_income,
    net_income_after_donation: savings.net_income_after_donation,
  };
}

// Generate cache key from request parameters
function getCacheKey(formState: FormState): string {
  return JSON.stringify({ country: "us", ...toCalculateRequest(formState) });
}

function getUKCacheKey(formState: UKFormState): string {
  return JSON.stringify({ country: "uk", ...formState });
}

/**
 * Point the address bar at the inputs behind the result on screen, or at no
 * link when a link cannot reproduce them: an older link would reload a
 * different household.
 */
function syncUrl(formState: FormState) {
  setHouseholdParams(isShareable(formState) ? toSearchParams(formState) : "");
}

/**
 * How long an answer changed in the review waits before recalculating, so
 * a quick run of changes, such as arrow keys moving through the states,
 * asks for one result.
 */
export const EDIT_IN_PLACE_DELAY_MS = 400;

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      retry: 1,
      staleTime: 5 * 60 * 1000, // 5 minutes
    },
  },
});

function Calculator() {
  const [country, setCountry] = useState<Country>("us");
  const [formState, setFormStateInternal] =
    useState<FormState>(DEFAULT_FORM_STATE);
  const [ukFormState, setUKFormStateInternal] =
    useState<UKFormState>(DEFAULT_UK_FORM_STATE);
  const [published, setPublished] = useState<USPublished | null>(null);
  const [ukPublished, setUKPublished] = useState<UKPublished | null>(null);
  // Where the headline and curve of the form on screen stand.
  const [headlineStatus, setHeadlineStatus] = useState<FullStatus>(null);
  const [curveStatus, setCurveStatus] = useState<FullStatus>(null);
  const [ukCurveStatus, setUKCurveStatus] = useState<FullStatus>(null);
  // The latest inputs, read after an await so that a slow response never
  // lands on inputs the user has since changed.
  const formRef = useRef<FormState>(formState);
  const ukFormRef = useRef<UKFormState>(ukFormState);
  // Bumped when a shared link fills the form, so InputForm opens confirmed.
  const [prefillKey, setPrefillKey] = useState(0);
  const [pendingPrefillCalc, setPendingPrefillCalc] = useState(false);
  const cacheRef = useRef<ResultCache>(new Map());
  // Set by the first US calculation; from then on an answer changed in the
  // review recalculates.
  const calculatedRef = useRef(false);
  const editTimerRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const [editPending, setEditPending] = useState(false);
  // Set when switching to the UK stops a waiting recalculation, which runs
  // on coming back.
  const editOwedRef = useRef(false);
  // The US request out for each set of answers. Asking again while one is
  // out joins it, so each answer's loading and failure have one owner.
  const usInFlightRef = useRef(new Map<string, Promise<void>>());
  // The latest UK request per cache key, so an earlier request for the same
  // inputs (Calculate clicked twice) cannot overwrite the curve's status.
  const latestRequestRef = useRef(new Map<string, number>());
  const startRequest = (key: string) => {
    const id = (latestRequestRef.current.get(key) ?? 0) + 1;
    latestRequestRef.current.set(key, id);
    return () => latestRequestRef.current.get(key) === id;
  };
  const cacheUpdate = (key: string, entry: CacheEntry) => {
    cacheRef.current.set(key, { ...cacheRef.current.get(key), ...entry });
  };

  const {
    data: statesData,
    isLoading: statesLoading,
    isError: statesError,
    error: statesErrorData,
  } = useStates();

  const savingsMutation = useCalculateSavings();
  const calculateMutation = useCalculateDonation();
  const ukSavingsMutation = useCalculateUKSavings();
  const ukCalculateMutation = useCalculateUKDonation();
  // Bunching needs only the headline, so it runs alongside the curve.
  const bunching = useBunching(
    country === "us" && published ? published.request : null,
    published ? published.headline.tax_savings : null,
  );

  const publishUS = useCallback(
    (
      state: FormState,
      headline: Headline,
      result: CalculateResponse | null,
    ) => {
      setPublished({
        headline,
        result,
        request: toCalculateRequest(state),
        form: state,
      });
      syncUrl(state);
    },
    [],
  );

  // Check cache and update results when form state changes
  const setFormState = useCallback(
    (newState: FormState) => {
      formRef.current = newState;
      setFormStateInternal(newState);
      // Answers that cannot be calculated show no result, not even one for
      // an equal request (0% and 1% of $40 both ask about a $0 gift).
      const cached = isReadyToCalculate(newState)
        ? cacheRef.current.get(getCacheKey(newState))
        : undefined;
      if (cached?.headline && showable(cached)) {
        publishUS(newState, cached.headline, cached.result ?? null);
      } else {
        setPublished(null);
        // The next calculation may be a while off, or fail.
        if (!isShareable(newState)) setHouseholdParams("");
      }
      setHeadlineStatus(cached?.headlineStatus ?? null);
      setCurveStatus(cached?.curveStatus ?? null);
    },
    [publishUS],
  );

  const setUKFormState = useCallback((newState: UKFormState) => {
    ukFormRef.current = newState;
    setUKFormStateInternal(newState);
    const cached = cacheRef.current.get(getUKCacheKey(newState));
    setUKPublished(
      cached?.ukHeadline
        ? {
            headline: cached.ukHeadline,
            result: cached.ukResult ?? null,
            form: newState,
          }
        : null,
    );
    setUKCurveStatus(cached?.ukCurveStatus ?? null);
  }, []);

  const handleCalculate = useCallback(
    async (stateOverride?: FormState, { inPlace = false } = {}) => {
      if (country === "uk") {
        const ukState = ukFormState;
        const cacheKey = getUKCacheKey(ukState);
        const cached = cacheRef.current.get(cacheKey);
        if (cached?.ukHeadline && cached.ukResult) {
          setUKPublished({
            headline: cached.ukHeadline,
            result: cached.ukResult,
            form: ukState,
          });
          setUKCurveStatus(null);
          return;
        }
        const request = {
          income: ukState.income,
          region: ukState.region,
          gift_aid: ukState.gift_aid,
          is_married: ukState.is_married,
          num_children: ukState.num_children,
          year: ukState.year,
        };
        // Publish only while the inputs still match what was calculated,
        // labelled with the current inputs.
        const isShown = () => getUKCacheKey(ukFormRef.current) === cacheKey;
        const isLatest = startRequest(cacheKey);
        const kept = () => cacheRef.current.get(cacheKey)?.ukResult;
        const show = (
          headline: Headline,
          result: UKCalculateResponse | null,
        ) => setUKPublished({ headline, result, form: ukFormRef.current });

        if (!cached?.ukHeadline) setUKPublished(null);
        setUKCurveStatus(null);
        await fetchHeadlineFirst({
          cachedHeadline: cached?.ukHeadline,
          fetchHeadline: async () =>
            ukHeadlineFrom(await ukSavingsMutation.mutateAsync(request)),
          fetchFull: () => ukCalculateMutation.mutateAsync(request),
          storeHeadline: (ukHeadline) => cacheUpdate(cacheKey, { ukHeadline }),
          storeFull: (ukResult) =>
            cacheUpdate(cacheKey, { ukResult, ukCurveStatus: null }),
          storeFullStatus: (status) => {
            if (!isLatest()) return;
            cacheUpdate(cacheKey, {
              ukCurveStatus: status === "failed" && kept() ? null : status,
            });
          },
          showHeadline: (headline) => show(headline, kept() ?? null),
          // Any curve for these inputs shows, even one from an earlier
          // request that finished after a later one failed.
          showFull: (result) => {
            const headline = cacheRef.current.get(cacheKey)?.ukHeadline;
            if (headline) show(headline, result);
            setUKCurveStatus(null);
          },
          showFullStatus: (status) => {
            if (!isLatest()) return;
            setUKCurveStatus(status === "failed" && kept() ? null : status);
          },
          isCurrent: isShown,
        });
        return;
      }

      calculatedRef.current = true;
      const state = stateOverride ?? formState;
      const request = toCalculateRequest(state);
      const cacheKey = getCacheKey(state);
      const cached = cacheRef.current.get(cacheKey);
      if (cached?.headline && cached.result) {
        publishUS(state, cached.headline, cached.result);
        setCurveStatus(null);
        return;
      }
      const running = usInFlightRef.current.get(cacheKey);
      if (running) return running;
      // Publish only while the inputs still match what was calculated, and
      // can be calculated. An equivalent edit (10% of $160,000 rewritten as
      // $16,000) keeps the same request, so label the result with the
      // current inputs.
      const isShown = () =>
        getCacheKey(formRef.current) === cacheKey &&
        isReadyToCalculate(formRef.current);
      const kept = () => cacheRef.current.get(cacheKey)?.result;
      const headlineFor = (status: FullStatus) => {
        cacheUpdate(cacheKey, { headlineStatus: status });
        if (isShown()) setHeadlineStatus(status);
      };

      if (!cached?.headline) setPublished(null);
      setCurveStatus(null);
      // The headline first, from two simulations; then the curve, from the
      // donation sweep, and the next-dollar rate, from a run above the gift.
      const run = fetchHeadlineFirst({
        cachedHeadline: cached?.headline,
        fetchHeadline: async () => {
          headlineFor("loading");
          try {
            return await savingsMutation.mutateAsync(request);
          } catch (error) {
            headlineFor("failed");
            throw error;
          }
        },
        fetchFull: () => calculateMutation.mutateAsync(request),
        storeHeadline: (headline) => {
          cacheUpdate(cacheKey, { headline });
          headlineFor(null);
        },
        storeFull: (result) =>
          cacheUpdate(cacheKey, { result, curveStatus: null }),
        storeFullStatus: (status) =>
          cacheUpdate(cacheKey, {
            curveStatus: status === "failed" && kept() ? null : status,
          }),
        showHeadline: (headline) =>
          publishUS(formRef.current, headline, kept() ?? null),
        showFull: (result) => {
          const headline = cacheRef.current.get(cacheKey)?.headline;
          if (headline) publishUS(formRef.current, headline, result);
          setCurveStatus(null);
        },
        showFullStatus: (status) =>
          setCurveStatus(status === "failed" && kept() ? null : status),
        isCurrent: isShown,
        // An answer changed in the review may be passed over within
        // seconds; its curve waits until the user comes back to it.
        skipStaleFull: inPlace,
      });
      usInFlightRef.current.set(cacheKey, run);
      try {
        await run;
      } finally {
        if (usInFlightRef.current.get(cacheKey) === run) {
          usInFlightRef.current.delete(cacheKey);
        }
      }
    },
    [
      country,
      formState,
      ukFormState,
      savingsMutation,
      calculateMutation,
      ukSavingsMutation,
      ukCalculateMutation,
      publishUS,
    ],
  );

  const cancelEditRecalc = useCallback(() => {
    if (editTimerRef.current !== null) clearTimeout(editTimerRef.current);
    editTimerRef.current = null;
    editOwedRef.current = false;
    setEditPending(false);
  }, []);
  useEffect(() => cancelEditRecalc, [cancelEditRecalc]);

  // An answer changed in the review. Once a result has been asked for, the
  // result follows the answers without a walk back through the steps.
  const editInPlace = useCallback(
    (change: (form: FormState) => FormState) => {
      const next = change(formRef.current);
      setFormState(next);
      cancelEditRecalc();
      if (!calculatedRef.current || !isReadyToCalculate(next)) return;
      // setFormState has shown a cached result, or the loading state of a
      // request already out for these answers; ask only for what is missing.
      const key = getCacheKey(next);
      const cached = cacheRef.current.get(key);
      if ((cached?.headline && cached.result) || usInFlightRef.current.has(key)) {
        return;
      }
      // Results shows its loading state until the headline is shown.
      if (!showable(cached)) setEditPending(true);
      editTimerRef.current = setTimeout(() => {
        editTimerRef.current = null;
        setEditPending(false);
        // The latest answers, in case another change came in between;
        // handleCalculate joins a request already out for them.
        if (isReadyToCalculate(formRef.current)) {
          handleCalculate(formRef.current, { inPlace: true }).catch(() => undefined);
        }
      }, EDIT_IN_PLACE_DELAY_MS);
    },
    [setFormState, cancelEditRecalc, handleCalculate],
  );

  // The US form stays on its review while the UK one shows, so a
  // recalculation waiting to start would run out of sight; it runs on
  // coming back instead.
  useEffect(() => {
    if (country !== "us") {
      if (editTimerRef.current !== null) {
        cancelEditRecalc();
        editOwedRef.current = true;
      }
    } else if (editOwedRef.current) {
      editOwedRef.current = false;
      editInPlace((form) => form);
    }
  }, [country, cancelEditRecalc, editInPlace]);

  // Fill the form from a shared link once. A complete link calculates; an
  // incomplete one opens on the first question it leaves unanswered.
  useEffect(() => {
    moveHouseholdOutOfQuery(HOUSEHOLD, hasHousehold);
    const prefilled = applySearchParams(DEFAULT_FORM_STATE, householdParams());
    if (JSON.stringify(prefilled) === JSON.stringify(DEFAULT_FORM_STATE)) {
      return;
    }
    formRef.current = prefilled;
    setFormStateInternal(prefilled);
    setPrefillKey((k) => k + 1);
    if (isReadyToCalculate(prefilled)) setPendingPrefillCalc(true);
  }, []);

  useEffect(reloadOnHouseholdLink, []);

  useEffect(() => {
    if (pendingPrefillCalc) {
      setPendingPrefillCalc(false);
      handleCalculate(formState).catch(() => undefined);
    }
  }, [pendingPrefillCalc, formState, handleCalculate]);

  // Only the headline holds the page; the charts load after it. The US
  // status is that of the answers on screen: an answer changed in the review
  // can leave another answer's request running or failed. A failed answer
  // waiting to be asked again shows the wait, not the failure.
  const isCalculating =
    country === "uk"
      ? ukSavingsMutation.isPending
      : headlineStatus === "loading";
  const hasError =
    country === "uk"
      ? ukSavingsMutation.isError
      : headlineStatus === "failed" && !editPending;
  const shownCurveStatus = country === "uk" ? ukCurveStatus : curveStatus;

  // Only show loading for US states - UK doesn't need to load regions
  if (country === "us" && statesLoading) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-500" />
      </div>
    );
  }

  if (country === "us" && statesError) {
    return (
      <div className="min-h-screen bg-gray-50 flex items-center justify-center">
        <div className="bg-red-50 border border-red-200 rounded-lg p-6 max-w-md">
          <h2 className="text-lg font-semibold text-red-700 mb-2">
            Failed to load states
          </h2>
          <p className="text-red-600 text-sm">
            {statesErrorData instanceof Error
              ? statesErrorData.message
              : "Could not connect to API"}
          </p>
          <button
            onClick={() => window.location.reload()}
            className="mt-4 px-4 py-2 bg-red-600 text-white rounded-md hover:bg-red-700"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  const states = statesData?.states || [];

  // Convert UK result to US-compatible format for Results component
  const ukResult = ukPublished?.result ?? null;
  const ukResultAsUS: CalculateResponse | null = ukResult
    ? {
        donation_amount: ukResult.gift_aid,
        baseline_net_tax: ukResult.baseline_net_tax,
        net_tax_at_donation: ukResult.net_tax_at_donation,
        tax_savings: ukResult.tax_savings,
        marginal_savings_rate: ukResult.marginal_savings_rate,
        baseline_net_income: ukResult.baseline_net_income,
        net_income_after_donation: ukResult.net_income_after_donation,
        curve: ukResult.curve,
      }
    : null;

  const taxInfo =
    country === "us" && formState.household.state ? (
      <TaxInfo stateCode={formState.household.state} />
    ) : null;

  return (
    <div className="min-h-screen bg-gray-50 flex flex-col">
      <Header />

      <main className="max-w-7xl mx-auto px-4 py-8 sm:px-6 lg:px-8 flex-1 w-full">
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-8">
          {/* Left Column - Input Form */}
          <div className="lg:col-span-1 space-y-6">
            {/* Country Selector - full width of input column */}
            <div
              className="flex rounded-lg border border-gray-300 overflow-hidden"
              role="group"
              aria-label="Country"
            >
              <button
                type="button"
                onClick={() => setCountry("us")}
                aria-pressed={country === "us"}
                className={`flex-1 py-2 px-4 text-sm font-medium transition-colors ${
                  country === "us"
                    ? "bg-teal-600 text-white"
                    : "bg-white text-gray-700 hover:bg-gray-50"
                }`}
              >
                United States
              </button>
              <button
                type="button"
                onClick={() => setCountry("uk")}
                aria-pressed={country === "uk"}
                className={`flex-1 py-2 px-4 text-sm font-medium border-l border-gray-300 transition-colors ${
                  country === "uk"
                    ? "bg-teal-600 text-white"
                    : "bg-white text-gray-700 hover:bg-gray-50"
                }`}
              >
                United Kingdom
              </button>
            </div>
            {/* Both forms stay mounted, so switching country and back keeps
                the user's place in each. */}
            <div hidden={country !== "us"}>
              <InputForm
                key={prefillKey}
                formState={formState}
                setFormState={setFormState}
                states={states}
                onCalculate={() => {
                  cancelEditRecalc();
                  handleCalculate(formRef.current).catch(() => undefined);
                }}
                onEditInPlace={editInPlace}
                onLeaveReview={cancelEditRecalc}
                isCalculating={isCalculating}
                prefilled={prefillKey > 0}
              />
              {/* On small screens the programs follow the results. */}
              <div className="hidden lg:block">{taxInfo}</div>
            </div>
            <div hidden={country !== "uk"}>
              <UKInputForm
                active={country === "uk"}
                formState={ukFormState}
                setFormState={setUKFormState}
                onCalculate={() => {
                  handleCalculate().catch(() => undefined);
                }}
                isCalculating={isCalculating}
              />
            </div>
          </div>

          {/* Right Column - Results */}
          <div className="lg:col-span-2 space-y-6">
            {hasError && (
              <div className="bg-red-50 border border-red-200 rounded-lg p-4">
                <p className="text-red-700">
                  The calculation didn&apos;t finish. The server may be busy;
                  please try again in a moment.
                </p>
              </div>
            )}
            <Results
              headline={
                country === "uk"
                  ? (ukPublished?.headline ?? null)
                  : (published?.headline ?? null)
              }
              result={
                country === "uk" ? ukResultAsUS : (published?.result ?? null)
              }
              isCalculating={
                isCalculating || (country === "us" && editPending)
              }
              progressKey={country === "uk" ? "uk" : getCacheKey(formState)}
              isLoadingCurve={shownCurveStatus === "loading"}
              curveFailed={shownCurveStatus === "failed"}
              currency={country === "uk" ? "GBP" : "USD"}
              year={
                country === "uk"
                  ? (ukPublished?.form.year ?? ukFormState.year)
                  : (published?.form.household.year ?? formState.household.year)
              }
              pledgePercent={
                country === "us" && published?.form.mode === "pledge"
                  ? published.form.pledge_percent
                  : null
              }
              bunching={
                country === "us"
                  ? {
                      data: bunching.data ?? null,
                      isLoading: bunching.isLoading && bunching.fetchStatus !== "idle",
                      isError: bunching.isError,
                    }
                  : null
              }
            />
            {/* Shown with an answer. Hidden, not removed, while there is none,
                so that a half-typed address survives a recalculation. */}
            <div
              hidden={
                !(country === "uk" ? ukPublished : published)?.headline ||
                isCalculating ||
                (country === "us" && editPending)
              }
            >
              <NewsletterSignup country={country} />
            </div>
            <div className="lg:hidden">{taxInfo}</div>
            <Faq />
          </div>
        </div>
      </main>

      <p className="max-w-7xl mx-auto px-4 pb-8 sm:px-6 lg:px-8 w-full text-xs text-gray-500">
        Estimates from PolicyEngine&apos;s open-source tax models. Consult a tax
        professional for your situation.{" "}
        <a
          href="https://github.com/PolicyEngine/givecalc"
          target="_blank"
          rel="noopener noreferrer"
          className="text-primary-600 hover:text-primary-700"
        >
          View source
        </a>
      </p>
    </div>
  );
}

export default function App() {
  return (
    <QueryClientProvider client={queryClient}>
      <Calculator />
    </QueryClientProvider>
  );
}
