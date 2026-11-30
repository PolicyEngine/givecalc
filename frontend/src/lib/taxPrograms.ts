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
      "In 2025, Arizona filers who take the standard deduction raise it by 34% of the gifts they could have itemized. From 2026, they add charitable gifts to it, up to $1,000 ($2,000 for joint filers). The statute does not name heads of household, and GiveCalc uses $1,000 for them. From 2026, GiveCalc subtracts 0.5% of federal adjusted gross income (AGI) from otherwise deductible gifts before calculating this increase. Arizona's statute does not apply that floor here, so GiveCalc can understate the deduction. Arizona also offers dollar-for-dollar credits, up to annual caps, for gifts to certified Qualifying Charitable Organizations and Qualifying Foster Care Charitable Organizations. GiveCalc does not include these credits, which depend on which organizations you give to.",
  },
  MS: {
    title: "Mississippi Foster Care Charitable Tax Credit",
    description:
      "Mississippi offers a dollar-for-dollar credit, up to an annual cap, for gifts to certified foster care charitable organizations. GiveCalc does not include this credit, which depends on which organizations you give to.",
  },
  VT: {
    title: "Vermont Charitable Contributions Credit",
    description:
      "GiveCalc models Vermont's nonrefundable credit at 5% of the first $20,000 of charitable gifts, whether or not you itemize on your federal return. The credit covers gifts allowable under the federal charitable deduction rules. It is unclear whether the 2026 federal 0.5% floor for itemizers or the federal caps for non-itemizers reduce the credit base. GiveCalc applies neither.",
  },
  CO: {
    title: "Colorado Charitable Contribution Subtraction",
    description:
      "Colorado taxes federal taxable income, so a federal charitable deduction generally lowers Colorado tax too. Filers who take the federal standard deduction can also subtract charitable gifts above $500. Colorado applies the federal percentage-of-AGI limits and, from 2026, the federal 0.5% floor to that subtraction. GiveCalc applies neither, so it can overstate the subtraction. Filers with federal adjusted gross income (AGI) of $300,000 or more add back itemized deductions, or the standard deduction, above $12,000 ($16,000 for joint filers) in 2025 and $1,000 ($2,000 for joint filers) from 2026, so further itemized gifts can stop lowering their Colorado tax. A gift large enough to make them itemize can raise it, because they lose the subtraction.",
  },
  NH: {
    title: "New Hampshire Education Tax Credit",
    description:
      "New Hampshire has no individual income tax from 2025. Its Education Tax Credit for gifts to scholarship organizations applies to business taxes, and GiveCalc does not include it.",
  },
  AL: {
    title: "Alabama Itemized Deduction",
    description: "Alabama matches the federal itemized deduction amount.",
  },
  AR: {
    title: "Arkansas Itemized Deduction",
    description:
      "Arkansas itemizers deduct charitable gifts under the federal rules as they stood on January 1, 2019, so the 2026 federal 0.5% floor does not apply. GiveCalc omits the floor and keeps the current federal limit of 60% of adjusted gross income (AGI) on cash gifts. The 2019 rules point to a 50% limit for 2026, which the state has not confirmed, so GiveCalc may overstate the deduction for cash gifts above half of AGI.",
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
      "In 2026, GiveCalc models Minnesota's itemized deduction limit using 3% of federal adjusted gross income (AGI) between $244,400 and $337,800 and 10% above $337,800, subject to a cap and a separate rule above $1,107,750. The two lower thresholds are halved for married filers filing separately. With Minnesota's standard deduction, the model subtracts half of eligible gifts above $500. Starting in 2026, it first takes 1% of AGI off those gifts, and Minnesota itemizers face the same 1% floor on their contribution base, generally federal AGI, in place of the federal 0.5% floor.",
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
    title: "New York Itemized Deduction",
    description:
      "New York filers can itemize whether or not they itemize on the federal return, and New York limits its itemized deductions at higher incomes. The limits begin above $100,000 of New York adjusted gross income (AGI) for single filers, $150,000 for heads of household and $200,000 for joint filers. Above $1 million, the itemized deduction is 50% of your allowable charitable deductions, and above $10 million it is 25%.",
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
      "Massachusetts lets filers deduct charitable gifts from Part B income, which includes wages, whether or not they itemize on the federal return. The 2026 federal 0.5% floor and the federal caps for non-itemizers do not apply to it. GiveCalc uses the current federal limit of 60% of adjusted gross income (AGI) on cash gifts. The federal rules Massachusetts follows point to a 50% limit for 2026, which the state has not confirmed, so GiveCalc may overstate the deduction for cash gifts above half of AGI.",
  },
  MI: {
    title: "Michigan Deduction",
    description:
      "Michigan does not provide a state specific deduction amount for charitable contributions.",
  },
  NV: {
    title: "Nevada",
    description:
      "Nevada has no individual income tax.",
  },
  NJ: {
    title: "New Jersey Deduction",
    description:
      "New Jersey allows no deduction for cash gifts to charity.",
  },
  OH: {
    title: "Ohio Deduction",
    description:
      "Ohio allows no deduction for general charitable gifts. Its deduction of up to $750 per taxpayer for gifts to qualifying pregnancy resource centers and its scholarship-organization credit are not in GiveCalc.",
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
      "Wisconsin allows no itemized deductions. Its nonrefundable credit equals 5% of qualifying itemized deductions, charitable gifts included, above the Wisconsin standard deduction. The 2026 federal 0.5% floor does not apply to it, and cash gifts generally count up to 50% of adjusted gross income (AGI) from 2026. GiveCalc omits the pre-2018 limit on itemized deductions that returns for high incomes in Wisconsin in 2026, so it can overstate the credit.",
  },
  WA: {
    title: "Washington Capital Gains Deduction",
    description:
      "Washington has no individual income tax in 2026, but it taxes certain long-term capital gains. For 2026, that tax allows a deduction for the part of your total qualifying gifts for the year above $290,000, up to $116,000. Gifts qualify if they go to organizations described in section 170(c) of the Internal Revenue Code that are principally directed and managed in Washington. For 2026, GiveCalc uses $284,000 and $114,000, and it assumes every gift you enter qualifies.",
  },
  CT: {
    title: "Connecticut Deduction",
    description:
      "Connecticut has no charitable deduction in its regular income tax. An itemized gift can lower the Connecticut minimum tax, which can apply if you owe federal alternative minimum tax. GiveCalc does not model that tax.",
  },
};

export function getTaxProgramsData(stateCode: string): TaxProgramsResponse {
  const stateProgram = STATE_PROGRAMS[stateCode];
  return {
    federal: FEDERAL_INFO,
    state: stateProgram || null,
  };
}
