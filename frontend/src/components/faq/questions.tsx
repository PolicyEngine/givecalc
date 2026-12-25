/**
 * The FAQ's questions and answers. Every figure comes from faqFigures.ts:
 * results from API runs of the households in faqCases.ts, and rules that
 * tests/test_faq_numbers.py checks against the PolicyEngine parameters.
 */

import type { ReactNode } from "react";
import { bunchingSentence } from "../Results";
import { FAQ_FIGURES, FAQ_RULES } from "../../lib/faqFigures";
import { US_FAQ_CASES } from "../../lib/faqCases";
import { formatCurrency, formatPercent } from "../../lib/format";
import { TAX_YEAR_OPTIONS, type FormState } from "../../lib/types";
import { toSearchParams } from "../../lib/urlState";

export interface FaqItem {
  id: string;
  question: string;
  answer: ReactNode;
}

const usd = (value: number) => formatCurrency(value);
const gbp = (value: number) => formatCurrency(value, "GBP");

/** A link that opens the example in the calculator, while it offers its year. */
export function exampleHref(
  form: FormState,
  offeredYears: readonly number[] = TAX_YEAR_OPTIONS,
): string | null {
  return offeredYears.includes(form.household.year)
    ? `#${toSearchParams(form)}`
    : null;
}

function ExampleLink({ form, place }: { form: FormState; place: string }) {
  const href = exampleHref(form);
  if (!href) return null;
  return (
    <>
      {" "}
      <a href={href} className="text-primary-600 hover:text-primary-700 underline">
        Open the {place} example
      </a>
    </>
  );
}

function Link({ href, children }: { href: string; children: ReactNode }) {
  return (
    <a
      href={href}
      target="_blank"
      rel="noopener noreferrer"
      className="text-primary-600 hover:text-primary-700 underline"
    >
      {children}
      <span className="sr-only"> (opens in a new tab)</span>
    </a>
  );
}

const { california, newYork, texas, florida, giftAid } = FAQ_FIGURES;
const { us, uk } = FAQ_RULES;
const singleCap = usd(us.non_itemizer_cap.single);
const jointCap = usd(us.non_itemizer_cap.joint);
const cashLimit = formatPercent(us.cash_gift_limit_share_of_agi, 0);
const limit = `${us.top_bracket_limit.numerator}/${us.top_bracket_limit.denominator}`;

/** Cents of tax saved per dollar of the larger gift's extra. */
function centsPerDollar(step: {
  gift: number;
  largerGift: number;
  extraSavings: number;
}): number {
  return Math.round((100 * step.extraSavings) / (step.largerGift - step.gift));
}

const centsPerExtraDollar = centsPerDollar(texas);
const floridaExcess = florida.overLimit.largerGift - florida.overLimit.gift;
const floridaFloor = us.itemizer_floor_share_of_agi * florida.wages;
const toCharity = giftAid.gift / (1 - uk.basic_rate);
const pencePerPound = Math.round((100 * uk.basic_rate) / (1 - uk.basic_rate));
const ukTaxYear = `${giftAid.year}/${giftAid.year + 1 - 2000}`;

export const FAQ_ITEMS: FaqItem[] = [
  {
    id: "what",
    question: "What does GiveCalc calculate?",
    answer: (
      <>
        <p>
          GiveCalc estimates what a cash gift to charity costs you after tax.
          It runs PolicyEngine&apos;s model of your household twice, without
          the gift and with it, and reports how much the gift lowers your net
          taxes: your taxes minus any benefits you receive.
        </p>
        <p>
          In the US, GiveCalc counts federal and state taxes, and the local
          income taxes PolicyEngine models, such as New York City&apos;s. State
          and local taxes can also count toward your federal itemized
          deductions, up to the federal cap. In the UK, it applies Gift Aid to
          your income tax. The charts show how your net taxes change with gifts
          from nothing up to your income.
        </p>
      </>
    ),
  },
  {
    id: "little-or-nothing",
    question: "Why did my gift save little or nothing?",
    answer: (
      <>
        <p>
          In the US, a gift lowers your federal income tax only through the
          part you can deduct. If you take the standard deduction, you can
          deduct up to {singleCap} of cash gifts from {us.year}, or {jointCap}{" "}
          on a joint return; in {california.earlierYear} you could deduct
          nothing. Above that, a larger gift lowers your federal income tax
          only once itemizing, gift included, would lower it more than the
          standard deduction does. Some states, such as California, let you
          itemize on the state return either way, so a larger gift can still
          lower your state tax.
        </p>
        <p>
          A single 30-year-old in California earning {usd(california.wages)}{" "}
          saves {usd(california.savings)} by giving {usd(california.gift)} in{" "}
          {california.year}, and the same{" "}
          {usd(california.largerGiftSavings)} by giving{" "}
          {usd(california.largerGift)}. In {california.earlierYear}, the{" "}
          {usd(california.gift)} gift saved{" "}
          {california.earlierYearSavings === 0
            ? "nothing"
            : usd(california.earlierYearSavings)}
          .
          <ExampleLink form={US_FAQ_CASES.california} place="California" />
        </p>
        <p>
          A larger deductible gift can move you into a lower federal tax
          bracket, where each extra dollar of deduction saves less. If you
          itemize, the federal deduction for cash gifts to qualifying public
          charities is generally limited to {cashLimit}{" "}
          of your adjusted gross income for the year. Giving more than the
          limit adds no deduction for that year. From {us.year}, itemizers
          then subtract{" "}
          {formatPercent(us.itemizer_floor_share_of_agi, 1)} of that income
          from the gifts the percentage limits allow. In your results,
          “Average savings per extra dollar” is the reduction in net taxes per
          dollar over the next {usd(us.next_dollars)} above your gift. The range
          widens when the gap between your taxes and benefits at your gift is
          about $500,000 or more. A negative rate means the model estimates
          that giving more increases net taxes. In some states, such as DC,
          Montana, Utah and Virginia, this can happen where GiveCalc has you
          itemize because that lowers your federal tax, even though it raises
          your state tax by more. Taking the federal standard deduction could
          then cost you less. In Oregon, from 2026, it can happen where
          itemizing on the state return replaces the deduction for people who
          do not itemize.
          {/* 26 U.S.C. 170(b)(1)(G) and (H) define the cash limit and
              contribution base; (b)(1)(I), the floor on gifts otherwise
              allowable. */}
        </p>
        <p>
          Take a single 30-year-old earning {usd(florida.wages)} in Florida,
          which has no state income tax. Giving{" "}
          {usd(florida.upper.largerGift)} instead of{" "}
          {usd(florida.upper.gift)} in {florida.year} saves{" "}
          {usd(florida.upper.extraSavings)} more:{" "}
          {centsPerDollar(florida.upper)} cents for each extra dollar. Giving{" "}
          {usd(florida.lower.largerGift)} instead of{" "}
          {usd(florida.lower.gift)} saves {usd(florida.lower.extraSavings)}{" "}
          more, {centsPerDollar(florida.lower)} cents a dollar, because the
          larger gifts bring their taxable income into a lower bracket.
          Giving {usd(florida.overLimit.largerGift)} instead of{" "}
          {usd(florida.overLimit.gift)}, which is {cashLimit} of their
          income, saves{" "}
          {Math.round(florida.overLimit.extraSavings) === 0
            ? "nothing more"
            : `${usd(florida.overLimit.extraSavings)} more`}{" "}
          that year. With the larger gift, federal law lets them carry{" "}
          {usd(floridaExcess + floridaFloor)} forward for up to five years:
          the {usd(floridaExcess)} above the limit and the{" "}
          {usd(floridaFloor)} the{" "}
          {formatPercent(us.itemizer_floor_share_of_agi, 1)} floor disallows.
          GiveCalc does not model carryforwards.
          {/* 26 U.S.C. 170(b)(1)(G)(ii) and (d)(1)(A); (d)(1)(C) adds the
              floor's amount in a year with an excess over the limits. */}
          <ExampleLink
            form={US_FAQ_CASES.floridaLowerBracketMore}
            place={`${usd(florida.lower.largerGift)} Florida`}
          />
        </p>
        <p>
          In the UK, a basic-rate taxpayer saves nothing: Gift Aid&apos;s
          basic-rate relief goes to the charity.
        </p>
      </>
    ),
  },
  {
    id: "2026",
    question: `What changed for ${us.year}?`,
    answer: (
      <>
        <p>
          Three federal rules took effect in {us.year}, and GiveCalc applies
          all three to federal tax.
        </p>
        <ul className="list-disc pl-5 space-y-1">
          <li>
            Filers who take the standard deduction can deduct up to{" "}
            {singleCap} of cash gifts, or {jointCap}{" "}
            on a joint return.
          </li>
          <li>
            Itemizers deduct only the part of their gifts above{" "}
            {formatPercent(us.itemizer_floor_share_of_agi, 1)} of their
            adjusted gross income.
          </li>
          <li>
            Filers whose income before itemized deductions reaches the top{" "}
            {formatPercent(us.top_bracket_rate, 0)} bracket give up {limit} of
            their itemized deductions, up to {limit} of their income in that
            bracket.
          </li>
        </ul>
        <p>
          Take a single 30-year-old earning {usd(texas.wages)} in Texas,
          which has no state income tax. Giving {usd(texas.largerGift)} in{" "}
          {texas.year} saves {usd(texas.extraSavings)} more than giving{" "}
          {usd(texas.gift)}: {centsPerExtraDollar} cents for each extra
          dollar.
          <ExampleLink form={US_FAQ_CASES.texasMore} place="Texas" />
        </p>
      </>
    ),
  },
  {
    id: "share-of-income",
    question: "What does “Share of income” do?",
    answer: (
      <p>
        In the US calculator, choose &ldquo;Share of income&rdquo; in the first
        step and enter a percentage, such as 10%. GiveCalc then works out the
        gift from the income you enter in step 3: everyone&apos;s wages, tips,
        self-employment income, interest, dividends and capital gains, minus
        any losses. The UK calculator asks for an amount.
      </p>
    ),
  },
  {
    id: "bunching",
    question: "How does the bunching check work?",
    answer: (
      <>
        <p>
          After a US result, GiveCalc checks whether giving two years&apos;
          gifts at once would save more tax. It compares giving your gift in
          the year you chose and again the next year with giving twice the
          gift in the first year and nothing in the second. It keeps your
          household and income the same in the second year, with everyone a
          year older, and applies that year&apos;s tax rules.
        </p>
        <p>
          Bunching can lower your taxes when you itemize in the year you give
          and take the standard deduction in the year you skip. Take a single
          30-year-old earning {usd(newYork.wages)} who lives in New York,
          outside New York City.{" "}
          {bunchingSentence(newYork.bunching, newYork.gift, newYork.year)}
          <ExampleLink form={US_FAQ_CASES.newYork} place="New York" />
        </p>
        <p>
          For a gift in the latest year GiveCalc offers, pick an earlier year
          to run the check.
        </p>
      </>
    ),
  },
  {
    id: "gift-aid",
    question: "How does Gift Aid work in GiveCalc?",
    answer: (
      <>
        <p>
          With a Gift Aid declaration, a charity can claim the basic-rate tax
          on your gift:{" "}
          {pencePerPound}p for every &pound;1, so a {gbp(giftAid.gift)} gift
          gives the charity {gbp(toCharity)}. Your UK Income Tax and Capital
          Gains Tax for the tax year must together cover everything that
          charities and community amateur sports clubs can claim on your Gift
          Aid donations; otherwise HMRC can ask you to pay the difference.
          Taxpayers above the basic rate can also claim relief. For earnings, it
          is the gap between the basic rate and the rate of each higher band, on
          the part of that {gbp(toCharity)} that falls in the band. GiveCalc
          shows that saving as your tax relief.
        </p>
        <p>
          A donor in England, Wales or Northern Ireland earning{" "}
          {gbp(giftAid.higherRateIncome)} who gives {gbp(giftAid.gift)} in{" "}
          {ukTaxYear} saves {gbp(giftAid.higherRateSavings)}. One earning{" "}
          {gbp(giftAid.basicRateIncome)} saves{" "}
          {giftAid.basicRateSavings === 0
            ? "nothing"
            : gbp(giftAid.basicRateSavings)}
          , because the basic-rate relief goes to the charity.
        </p>
        <p>
          GiveCalc uses Scottish rates for donors in Scotland, where relief
          starts at the {formatPercent(uk.scottish_intermediate_rate, 0)}{" "}
          intermediate rate. Gift Aid also
          lowers the income that tapers the personal allowance above{" "}
          {gbp(uk.personal_allowance_taper_start)} and sets the High Income
          Child Benefit Charge, and GiveCalc counts both effects.
        </p>
      </>
    ),
  },
  {
    id: "leaves-out",
    question: "What does GiveCalc leave out?",
    answer: (
      <>
        <p>
          GiveCalc models cash gifts and assumes each one qualifies for the
          relief it applies. It leaves out:
        </p>
        <ul className="list-disc pl-5 space-y-1">
          <li>
            gifts of shares, property and goods. In the US, itemizers can
            deduct many of these.{" "}
            <Link href="https://www.irs.gov/pub/irs-prior/p526--2025.pdf">
              IRS Publication 526 for 2025
            </Link>{" "}
            explains that year&apos;s limits, and Worksheet 2-5 in{" "}
            <Link href="https://www.irs.gov/pub/irs-prior/p505--2026.pdf">
              IRS Publication 505 for 2026
            </Link>{" "}
            adds the floor that starts that year,{" "}
            {formatPercent(us.itemizer_floor_share_of_agi, 1)} of adjusted
            gross income;
          </li>
          <li>
            state tax credits and deductions that depend on which charity or
            fund you give to, such as Arizona&apos;s and Mississippi&apos;s
            credits. The exception is Washington&apos;s capital gains tax
            deduction, which GiveCalc includes, assuming your gifts qualify;
          </li>
          <li>
            US charitable deduction carryforwards. For itemizers, federal
            law lets you carry eligible gifts above the annual deduction limit
            forward for up to five years;
            {/* 26 U.S.C. 170(b)(1)(G)(ii) and (d)(1)(A); (d)(1)(C) covers
                amounts the 0.5% floor disallows. */}
          </li>
          <li>countries other than the US and the UK.</li>
        </ul>
        <p>
          GiveCalc treats each US gift as cash to a public charity. Gifts to
          donor-advised funds can&apos;t use the deduction for filers
          who don&apos;t itemize, and GiveCalc doesn&apos;t tell them apart.
          Use its estimates to plan, and ask a tax professional about your
          own return.
        </p>
      </>
    ),
  },
  {
    id: "stored",
    question: "Is my information stored?",
    answer: (
      <>
        <p>
          You can use GiveCalc without giving a name, email address or
          account. To calculate, your browser sends the household you enter to
          GiveCalc&apos;s server, which runs the model and sends back the
          result. GiveCalc&apos;s code saves none of it to a database or file. The server&apos;s log
          records each request&apos;s type, such as a savings calculation,
          whether it worked and how long it took, without the household.
        </p>
        <p>
          Each server keeps recent households and their results in memory to
          answer repeat questions faster, and drops them when it needs the room or shuts
          down.
        </p>
        <p>
          When a link can reproduce a US calculation, GiveCalc puts your
          inputs after the # in the page&apos;s address so you can share it.
          Your browser&apos;s history keeps that address. Browsers don&apos;t
          send the part after the # to the site&apos;s host, but opening the
          link calculates again, which sends the household to
          GiveCalc&apos;s server. Older links, with the inputs after a ?, also
          send them to the host.
        </p>
        <p>
          If you subscribe to our newsletter under your results, your browser
          sends your email address and whether you used the US or UK calculator
          to Mailchimp, which keeps our mailing list. Mailchimp gets none of
          your answers or results.
        </p>
      </>
    ),
  },
  {
    id: "model",
    question: "Where does the model come from?",
    answer: (
      <p>
        GiveCalc runs PolicyEngine&apos;s open-source models of taxes and
        benefits,{" "}
        <Link href="https://github.com/PolicyEngine/policyengine-us">
          policyengine-us
        </Link>{" "}
        and{" "}
        <Link href="https://github.com/PolicyEngine/policyengine-uk">
          policyengine-uk
        </Link>
        . PolicyEngine is a nonprofit that provides free, open source software
        to compute the impact of public policy. It publishes the code for{" "}
        <Link href="https://github.com/PolicyEngine/givecalc">GiveCalc</Link>{" "}
        and both models on GitHub.
      </p>
    ),
  },
];
