/**
 * Hardcoded tax program data for instant UI load (avoids Cloud Run cold start)
 */

import type { TaxProgramsResponse } from "./types";

const FEDERAL_INFO = {
  title: "Federal Charitable Deduction",
  description:
    "If you itemize, you can deduct cash gifts to qualifying charities up to 60% of your adjusted gross income (AGI). From 2026, itemizers deduct only the part of their gifts above 0.5% of AGI, and filers who take the standard deduction can deduct up to $1,000 of cash gifts ($2,000 for joint filers).",
};

export const STATE_PROGRAMS: Record<string, { title: string; description: string }> = {
  AZ: {
    title: "Arizona Charitable Deduction and Credits",
    description:
      "From 2026, Arizona filers who take the standard deduction add charitable gifts to it, up to $1,000 ($2,000 for joint filers), and GiveCalc includes this. Arizona also offers dollar-for-dollar credits, up to annual caps, for gifts to certified Qualifying Charitable Organizations and Qualifying Foster Care Charitable Organizations. GiveCalc does not include these credits, which depend on which organizations you give to.",
  },
  MS: {
    title: "Mississippi Foster Care Charitable Tax Credit",
    description:
      "Mississippi offers a dollar-for-dollar credit, up to an annual cap, for gifts to certified foster care charitable organizations. GiveCalc does not include this credit, which depends on which organizations you give to.",
  },
  VT: {
    title: "Vermont Charitable Contributions Credit",
    description:
      "GiveCalc models Vermont's nonrefundable credit at 5% of the first $20,000 in eligible charitable contributions. The modeled credit is independent of the federal charitable deduction.",
  },
  CO: {
    title: "Colorado Charitable Contribution Subtraction",
    description:
      "Colorado taxes federal taxable income, so the federal charitable deduction also lowers Colorado tax. Filers who claim the federal standard deduction can also subtract charitable gifts above $500. From 2026 Colorado first sets aside gifts up to 0.5% of federal adjusted gross income (AGI); GiveCalc does not yet apply that floor to the subtraction, so it overstates the subtraction by up to 0.5% of AGI.",
  },
  NH: {
    title: "New Hampshire Education Tax Credit",
    description:
      "New Hampshire has no individual income tax from 2025, so gifts do not change your state tax. Its Education Tax Credit for gifts to scholarship organizations applies to business taxes, and GiveCalc does not include it.",
  },
  AL: {
    title: "Alabama Itemized Deduction",
    description: "Alabama matches the federal itemized deduction amount.",
  },
  AR: {
    title: "Arkansas Itemized Deduction",
    description:
      "Arkansas itemizers deduct charitable gifts under the federal rules as they stood on January 1, 2019, so the 2026 federal 0.5% floor does not apply.",
  },
  CA: {
    title: "California Itemized Deduction Match",
    description: "California matches the federal itemized deduction amount.",
  },
  DC: {
    title: "DC Itemized Deduction Match",
    description: "DC matches the federal itemized deduction amount.",
  },
  DE: {
    title: "Delaware Itemized Deduction Match",
    description: "Delaware matches the federal itemized deduction amount.",
  },
  GA: {
    title: "Georgia Itemized Deduction Match",
    description: "Georgia matches the federal itemized deduction amount.",
  },
  HI: {
    title: "Hawaii Itemized Deduction Match",
    description: "Hawaii matches the federal itemized deduction amount.",
  },
  IA: {
    title: "Iowa Itemized Deduction Match",
    description: "Iowa matches the federal itemized deduction amount.",
  },
  ID: {
    title: "Idaho Itemized Deduction Match",
    description: "Idaho matches the federal itemized deduction amount.",
  },
  KS: {
    title: "Kansas Itemized Deduction Match",
    description: "Kansas matches the federal itemized deduction amount.",
  },
  KY: {
    title: "Kentucky Itemized Deduction Match",
    description: "Kentucky matches the federal itemized deduction amount.",
  },
  MD: {
    title: "Maryland Itemized Deduction Match",
    description: "Maryland matches the federal itemized deduction amount.",
  },
  ME: {
    title: "Maine Itemized Deduction Match",
    description: "Maine matches the federal itemized deduction amount.",
  },
  MN: {
    title: "Minnesota Reduced Itemized Deductions",
    description:
      "In 2026, GiveCalc models Minnesota's itemized deduction limit using 3% of federal adjusted gross income (AGI) between $244,400 and $337,800 and 10% above $337,800, subject to a cap and a separate rule above $1,107,750. The two lower thresholds are halved for married filers filing separately. With Minnesota's standard deduction, the model subtracts half of eligible gifts that remain after a floor of 1% of AGI and a further $500. For itemizers too, Minnesota counts only gifts above 1% of AGI, in place of the federal 0.5% floor.",
  },
  MO: {
    title: "Missouri Itemized Deduction Match",
    description: "Missouri matches the federal itemized deduction amount.",
  },
  MT: {
    title: "Montana Itemized Deduction Match",
    description: "Montana matches the federal itemized deduction amount.",
  },
  NC: {
    title: "North Carolina Itemized Deduction Match",
    description: "North Carolina matches the federal itemized deduction amount.",
  },
  ND: {
    title: "North Dakota Itemized Deduction Match",
    description: "North Dakota matches the federal itemized deduction amount.",
  },
  NE: {
    title: "Nebraska Itemized Deduction Match",
    description: "Nebraska matches the federal itemized deduction amount.",
  },
  NM: {
    title: "New Mexico Itemized Deduction Match",
    description:
      "New Mexico matches the federal itemized deduction amount and is reduced by the standard deduction amount.",
  },
  NY: {
    title: "New York Itemized Deduction Match",
    description: "New York matches the federal itemized deduction amount.",
  },
  OR: {
    title: "Oregon Itemized Deduction Match",
    description: "Oregon matches the federal itemized deduction amount.",
  },
  VA: {
    title: "Virginia Reduced Itemized Deductions",
    description:
      "In 2026, GiveCalc models a limit on Virginia itemized deductions when federal adjusted gross income exceeds $408,900 for joint filers and qualifying surviving spouses, $374,800 for heads of household, $340,750 for single filers, or $204,450 for married filers filing separately.",
  },
  SD: {
    title: "South Dakota Deduction",
    description:
      "South Dakota does not provide a state specific deduction amount for charitable contributions.",
  },
  AK: {
    title: "Alaska Deduction",
    description:
      "Alaska does not provide a state specific deduction amount for charitable contributions.",
  },
  FL: {
    title: "Florida Deduction",
    description:
      "Florida does not provide a state specific deduction amount for charitable contributions.",
  },
  IL: {
    title: "Illinois Deduction",
    description:
      "Illinois does not provide a state specific deduction amount for charitable contributions.",
  },
  IN: {
    title: "Indiana Deduction",
    description:
      "Indiana does not provide a state specific deduction amount for charitable contributions.",
  },
  LA: {
    title: "Louisiana Deduction",
    description:
      "Louisiana does not provide a state specific deduction amount for charitable contributions.",
  },
  MA: {
    title: "Massachusetts Charitable Deduction",
    description:
      "Massachusetts lets every filer, whether or not they itemize, deduct charitable gifts from wages and other income it taxes at 5%. The 2026 federal 0.5% floor and $1,000 cap do not apply to it.",
  },
  MI: {
    title: "Michigan Deduction",
    description:
      "Michigan does not provide a state specific deduction amount for charitable contributions.",
  },
  NV: {
    title: "Nevada",
    description:
      "Nevada has no individual income tax, so gifts do not change your state tax.",
  },
  NJ: {
    title: "New Jersey Deduction",
    description:
      "New Jersey allows no deduction for cash gifts to charity.",
  },
  OH: {
    title: "Ohio Deduction",
    description:
      "Ohio allows no deduction for general charitable gifts. Its deduction of up to $750 for gifts to qualifying pregnancy resource centers and its scholarship-organization credit are not in GiveCalc.",
  },
  OK: {
    title: "Oklahoma Deduction",
    description:
      "Oklahoma does not provide a state specific deduction amount for charitable contributions.",
  },
  PA: {
    title: "Pennsylvania Deduction",
    description:
      "Pennsylvania does not provide a state specific deduction amount for charitable contributions.",
  },
  SC: {
    title: "South Carolina Deduction",
    description:
      "South Carolina does not provide a state specific deduction amount for charitable contributions.",
  },
  TN: {
    title: "Tennessee Deduction",
    description:
      "Tennessee does not provide a state specific deduction amount for charitable contributions.",
  },
  TX: {
    title: "Texas Deduction",
    description:
      "Texas does not provide a state specific deduction amount for charitable contributions.",
  },
  UT: {
    title: "Utah Deduction",
    description:
      "Utah does not provide a state specific deduction amount for charitable contributions.",
  },
  WV: {
    title: "West Virginia Deduction",
    description:
      "West Virginia does not provide a state specific deduction amount for charitable contributions.",
  },
  WY: {
    title: "Wyoming Deduction",
    description:
      "Wyoming does not provide a state specific deduction amount for charitable contributions.",
  },
  RI: {
    title: "Rhode Island Deduction",
    description:
      "Rhode Island does not provide a state specific deduction amount for charitable contributions.",
  },
  WI: {
    title: "Wisconsin Itemized Deduction Credit",
    description:
      "Wisconsin allows no itemized deductions. Its nonrefundable credit equals 5% of qualifying itemized deductions, charitable gifts included, above the Wisconsin standard deduction. The 2026 federal 0.5% floor does not apply to it.",
  },
  WA: {
    title: "Washington Deduction",
    description:
      "Washington does not provide a state specific deduction amount for charitable contributions.",
  },
  CT: {
    title: "Connecticut Deduction",
    description:
      "Connecticut does not provide a state specific deduction amount for charitable contributions.",
  },
};

export function getTaxProgramsData(stateCode: string): TaxProgramsResponse {
  const stateProgram = STATE_PROGRAMS[stateCode];
  return {
    federal: FEDERAL_INFO,
    state: stateProgram || null,
  };
}
