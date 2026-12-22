/**
 * Hardcoded tax program data for instant UI load (avoids Cloud Run cold start)
 */

import type { TaxProgramsResponse } from "./types";

const FEDERAL_INFO = {
  title: "Federal Charitable Deduction",
  description:
    "If you itemize, you can deduct cash gifts to qualifying charities up to 60% of your adjusted gross income (AGI). From 2026, itemizers deduct only the part of their gifts above 0.5% of AGI (the 0.5% floor), and filers who take the standard deduction can deduct up to $1,000 of cash gifts ($2,000 for joint filers).",
};

export const STATE_PROGRAMS: Record<string, { title: string; description: string }> = {
  AZ: {
    title: "Arizona Charitable Deduction and Credits",
    description:
      "In 2025, Arizona filers who take the standard deduction raise it by 34% of the gifts they could have itemized. From 2026, they add charitable gifts to it, up to $1,000 ($2,000 for joint filers). The statute does not name heads of household, and GiveCalc uses $1,000 for them. GiveCalc counts qualifying gifts in the year paid without applying the federal 0.5% floor to this increase. Arizona also offers dollar-for-dollar credits, up to annual caps, for gifts to certified Qualifying Charitable Organizations and Qualifying Foster Care Charitable Organizations. GiveCalc does not include these credits, which depend on which organizations you give to.",
  },
  MS: {
    title: "Mississippi Itemized Deduction and Credits",
    description:
      "Mississippi filers can deduct gifts if they itemize on the Mississippi return, whether or not they itemize on the federal return. GiveCalc applies the federal limits on gifts, including the 0.5% floor from 2026, which the state has not confirmed. It does not include Mississippi's dollar-for-dollar credits, up to annual caps, for gifts to certain certified charities, such as foster care organizations.",
  },
  VT: {
    title: "Vermont Charitable Contributions Credit",
    description:
      "GiveCalc models Vermont's nonrefundable credit at 5% of the first $20,000 of charitable gifts, whether or not you itemize on your federal return. The credit covers gifts allowable under the federal charitable deduction rules. It is unclear whether the 2026 federal 0.5% floor for itemizers or the federal caps for non-itemizers reduce the credit base. GiveCalc applies neither.",
  },
  CO: {
    title: "Colorado Charitable Contribution Subtraction",
    description:
      "Colorado taxes federal taxable income, so a federal charitable deduction generally lowers Colorado tax too. Filers who take the federal standard deduction can also subtract charitable gifts above $500. Colorado applies the federal percentage-of-AGI limits and, from 2026, the federal 0.5% floor to that subtraction. GiveCalc applies both. Filers with federal adjusted gross income (AGI) of $300,000 or more add back itemized deductions, or the standard deduction, above $12,000 ($16,000 for joint filers) in 2025 and $1,000 ($2,000 for joint filers) from 2026, so further itemized gifts can stop lowering their Colorado tax. A gift large enough to make them itemize can raise it, because they lose the subtraction.",
  },
  NH: {
    title: "New Hampshire Education Tax Credit",
    description:
      "New Hampshire has no individual income tax from 2025. Its Education Tax Credit for gifts to scholarship organizations applies to business taxes, and GiveCalc does not include it.",
  },
  AL: {
    title: "Alabama Itemized Deduction",
    description:
      "Alabama applies the federal charitable deduction limits, including the 0.5% floor from 2026, to Alabama adjusted gross income.",
  },
  AR: {
    title: "Arkansas Itemized Deduction",
    description:
      "Arkansas itemizers deduct charitable gifts under the federal rules as they stood on January 1, 2019, so the 2026 federal 0.5% floor does not apply. From 2026, GiveCalc limits cash gifts to 50% of Arkansas adjusted gross income (AGI). The 2019 rules point to this limit, which the state has not confirmed.",
  },
  CA: {
    title: "California Itemized Deduction",
    description:
      "California filers can deduct gifts if they itemize on the California return, whether or not they itemize on the federal return. California does not apply the 2026 federal 0.5% floor, and it limits cash gifts to 50% of federal adjusted gross income (AGI). It reduces itemized deductions at higher incomes.",
  },
  DC: {
    title: "DC Itemized Deduction",
    description:
      "DC filers can deduct gifts only if they itemize on the federal return, and DC reduces itemized deductions by 5% of DC adjusted gross income (AGI) above $200,000. From 2026, DC law also follows a federal rule that trims itemized deductions for filers in the top federal tax bracket. GiveCalc does not apply that rule to DC tax, so it can overstate DC savings for filers with federal AGI above $640,600 ($768,700 for joint filers) in 2026.",
  },
  DE: {
    title: "Delaware Itemized Deduction",
    description:
      "Delaware filers can deduct gifts if they itemize on the Delaware return, whether or not they itemize on the federal return. GiveCalc applies the federal limits on gifts, including the 0.5% floor from 2026, which the state has not confirmed for filers who itemize only on the Delaware return.",
  },
  GA: {
    title: "Georgia Itemized Deduction Match",
    description: "Georgia matches the federal itemized deduction amount.",
  },
  HI: {
    title: "Hawaii Charitable Deduction",
    description:
      "Hawaii filers can deduct gifts if they itemize on the Hawaii return, whether or not they itemize on the federal return. From 2026, GiveCalc counts itemized gifts only above 0.5% of Hawaii adjusted gross income, and filers who take Hawaii's standard deduction can deduct up to $1,000 of cash gifts ($2,000 for joint filers). Hawaii reduces itemized deductions at higher incomes.",
  },
  IA: {
    title: "Iowa Charitable Deduction",
    description:
      "Iowa taxes federal taxable income, so a federal charitable deduction generally lowers Iowa tax too. From 2026, that includes the federal deduction for non-itemizers.",
  },
  ID: {
    title: "Idaho Charitable Deduction",
    description:
      "Idaho filers can deduct gifts as part of their federal itemized deductions, less state and local income or sales taxes, when that total exceeds the standard deduction. From 2026, the federal deduction for non-itemizers lowers Idaho tax too. GiveCalc also counts it for federal itemizers who take Idaho's standard deduction, which the state has not confirmed.",
  },
  KS: {
    title: "Kansas Itemized Deduction",
    description:
      "Kansas filers can deduct gifts if they itemize on the Kansas return, whether or not they itemize on the federal return. From 2026, GiveCalc counts only the part of their gifts above 0.5% of federal adjusted gross income. The state has not said whether Kansas itemizers who take the federal standard deduction should instead count their first $1,000 of gifts ($2,000 for joint filers). If so, GiveCalc understates their savings on small gifts and overstates them on larger ones.",
  },
  KY: {
    title: "Kentucky Itemized Deduction",
    description:
      "Kentucky filers can deduct gifts if they itemize on the Kentucky return, whether or not they itemize on the federal return. Kentucky law follows the federal limits on gifts, including the 0.5% floor from 2026.",
  },
  MD: {
    title: "Maryland Itemized Deduction",
    description:
      "Maryland filers can generally deduct gifts only if they itemize on the federal return, and the deduction lowers county tax too. Maryland counts gifts at the federal amount and reduces itemized deductions by 7.5% of federal adjusted gross income above $200,000. Whether or not they itemize, filers can also subtract up to $1,000 of diapers and children's or feminine hygiene products, or cash designated to buy them, given to qualifying charities. GiveCalc does not include this subtraction.",
  },
  ME: {
    title: "Maine Itemized Deduction",
    description:
      "Maine filers can deduct gifts only if they itemize on the federal return, and gifts count toward Maine's cap on itemized deductions other than medical and dental expenses ($37,100 in 2026). The deduction also shrinks as income rises. In 2026, for single filers, it starts to shrink at $102,250 of Maine adjusted gross income and reaches zero at $177,250. The range is $153,400 to $265,900 for heads of household and $204,550 to $354,550 for joint filers.",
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
    title: "Montana Charitable Deduction",
    description:
      "Montana taxes federal taxable income, so a federal charitable deduction generally lowers Montana tax too. From 2026, that includes the federal deduction for non-itemizers. Montana generally does not let itemizers deduct state income tax, so an itemized gift lowers Montana tax only once the remaining itemized deductions exceed the federal standard deduction.",
  },
  NC: {
    title: "North Carolina Itemized Deduction",
    description:
      "North Carolina filers can deduct gifts if they itemize on the North Carolina return, whether or not they itemize on the federal return. From 2026, GiveCalc counts only the part of their gifts above 0.5% of federal adjusted gross income. The state has not said whether North Carolina itemizers who take the federal standard deduction should instead count their first $1,000 of gifts ($2,000 for joint filers). If so, GiveCalc understates their savings on small gifts and overstates them on larger ones.",
  },
  ND: {
    title: "North Dakota Charitable Deduction",
    description:
      "North Dakota taxes federal taxable income, so a federal charitable deduction generally lowers North Dakota tax too. From 2026, that includes the federal deduction for non-itemizers. In 2026, North Dakota does not tax about the first $50,000 of taxable income ($66,000 for heads of household, $83,000 for joint filers), so gifts save no North Dakota tax for filers below that.",
  },
  NE: {
    title: "Nebraska Itemized Deduction Match",
    description: "Nebraska matches the federal itemized deduction amount.",
  },
  NM: {
    title: "New Mexico Itemized Deduction",
    description:
      "New Mexico filers can deduct gifts only if they itemize on the federal return. New Mexico leaves out state and local income or sales taxes, so a gift lowers New Mexico tax only once the remaining itemized deductions exceed the federal standard deduction.",
  },
  NY: {
    title: "New York Itemized Deduction",
    description:
      "New York filers can itemize whether or not they itemize on the federal return, and New York limits its itemized deductions at higher incomes. The limits begin above $100,000 of New York adjusted gross income (AGI) for single filers, $150,000 for heads of household and $200,000 for joint filers. Above $1 million, the itemized deduction is 50% of your allowable charitable deductions, and above $10 million it is 25%.",
  },
  OR: {
    title: "Oregon Charitable Deduction",
    description:
      "Oregon filers can deduct gifts if they itemize on the Oregon return, whether or not they itemize on the federal return. From 2026, the federal 0.5% floor applies to itemized gifts, and filers who take the standard deduction on both returns can deduct up to $1,000 of cash gifts ($2,000 for joint filers). GiveCalc assumes that filers who itemize only on the Oregon return cannot claim that amount as well, which the state has not confirmed. A gift that lowers your federal tax can also shrink Oregon's subtraction for federal tax, which can reduce the Oregon savings or even raise your Oregon tax.",
  },
  VA: {
    title: "Virginia Itemized Deduction",
    description:
      "Virginia filers can generally deduct gifts only if they itemize on the federal return, and Virginia reduces itemized deductions at higher incomes. Above about $500,000 of federal adjusted gross income, an error in how GiveCalc calculates that reduction can overstate Virginia savings by hundreds of dollars or more, or understate them if you also deduct mortgage interest or property tax. GiveCalc does not include Virginia's separate deduction for gifts to its public school construction fund, which does not require itemizing.",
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
      "Massachusetts lets filers deduct charitable gifts from Part B income, which includes wages, whether or not they itemize on the federal return. The 2026 federal 0.5% floor and the federal caps for non-itemizers do not apply to it. From 2026, GiveCalc limits cash gifts to 50% of federal adjusted gross income (AGI). The federal rules Massachusetts follows point to this limit, which the state has not confirmed.",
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
    title: "Oklahoma Itemized Deduction",
    description:
      "Oklahoma filers can deduct gifts only if they itemize on the federal return. Gifts count at the federal amount, after the 0.5% floor from 2026, and do not count toward Oklahoma's $17,000 limit on itemized deductions.",
  },
  PA: {
    title: "Pennsylvania Deduction",
    description:
      "Pennsylvania does not provide a state specific deduction amount for charitable contributions.",
  },
  SC: {
    title: "South Carolina Deduction",
    description:
      "In 2025, South Carolina taxes federal taxable income but adds back state income tax. An itemized gift then lowers South Carolina tax only once the remaining itemized deductions exceed $15,000 ($22,500 for heads of household, $30,000 for joint filers). From 2026, South Carolina starts from federal adjusted gross income and allows no deduction for gifts. GiveCalc does not include South Carolina's credits for gifts to certain organizations.",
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
    title: "Utah Taxpayer Tax Credit",
    description:
      "Utah allows no deduction for gifts, but gifts can raise its taxpayer tax credit if you itemize on the federal return. Once you itemize, each extra dollar you deduct for gifts on the federal return adds six cents to the credit, before a reduction that grows with income. In 2026, that reduction can wipe out the credit for a single filer with about $100,000 of income. A small gift may then save no Utah tax, though a larger one can bring some of the credit back.",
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
      "Wisconsin allows no itemized deductions. Its nonrefundable credit equals 5% of qualifying itemized deductions, charitable gifts included, above the Wisconsin standard deduction. The 2026 federal 0.5% floor does not apply to it, and cash gifts generally count up to 50% of adjusted gross income (AGI) from 2026. GiveCalc applies the pre-2018 limit on itemized deductions that returns for high incomes in Wisconsin in 2026.",
  },
  WA: {
    title: "Washington Capital Gains Deduction",
    description:
      "Washington has no individual income tax in 2026, but it taxes certain long-term capital gains. For 2026, that tax allows a deduction for the part of your total qualifying gifts for the year above $290,000, up to $116,000. Gifts qualify if they go to organizations described in section 170(c) of the Internal Revenue Code that are principally directed and managed in Washington. GiveCalc assumes every gift you enter qualifies.",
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
