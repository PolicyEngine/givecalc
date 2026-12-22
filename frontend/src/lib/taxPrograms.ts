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
      "Arizona filers can deduct gifts if they itemize on the Arizona return, whether or not they itemize on the federal return. From 2026, the federal 0.5% floor applies to those itemized gifts. In 2025, Arizona filers who take the standard deduction raise it by 34% of the gifts they could have itemized. From 2026, they add charitable gifts to it, up to $1,000 ($2,000 for joint filers). The statute does not name heads of household, and GiveCalc uses $1,000 for them. GiveCalc counts qualifying gifts in the year paid without applying the federal 0.5% floor to this increase. Arizona also offers dollar-for-dollar credits, up to annual caps, for gifts to certified Qualifying Charitable Organizations and Qualifying Foster Care Charitable Organizations. GiveCalc does not add these credits to the savings on your gift, because they depend on which organizations you give to.",
  },
  MS: {
    title: "Mississippi Itemized Deduction and Credits",
    description:
      "Mississippi filers can deduct gifts if they itemize on the Mississippi return, whether or not they itemize on the federal return. GiveCalc applies the federal limits on gifts, including the 0.5% floor from 2026, which the state has not confirmed. Mississippi also offers dollar-for-dollar credits, up to annual caps, for gifts to certain certified charities, such as foster care organizations. GiveCalc does not add these credits to the savings on your gift.",
  },
  VT: {
    title: "Vermont Charitable Contributions Credit",
    description:
      "GiveCalc models Vermont's nonrefundable credit at 5% of the first $20,000 of charitable gifts, whether or not you itemize on your federal return. The credit covers gifts allowable under the federal charitable deduction rules. It is unclear whether the 2026 federal 0.5% floor for itemizers or the federal caps for non-itemizers reduce the credit base. GiveCalc applies neither.",
  },
  CO: {
    title: "Colorado Charitable Contribution Subtraction",
    description:
      "Colorado taxes federal taxable income but adds back state income tax, so itemizing a gift directly lowers Colorado tax only once the remaining itemized deductions, gifts included, exceed the federal standard deduction. Filers who take the federal standard deduction can subtract gifts above $500, after the federal limits and, from 2026, the federal 0.5% floor. From 2026, the federal deduction for non-itemizers generally lowers Colorado tax too. A gift large enough to make you itemize can save less Colorado tax than a smaller one, because you lose the subtraction. By statute, filers with federal adjusted gross income (AGI) of $300,000 or more add back itemized deductions, or the standard deduction, above $12,000 ($16,000 for joint filers) in 2025 and $1,000 ($2,000 for joint filers) from 2026, so itemized gifts do not directly lower their Colorado tax. An itemized gift can also change the federal deduction for business income, and with it your Colorado tax. GiveCalc does not include Colorado credits for gifts to certain organizations or funds.",
  },
  NH: {
    title: "New Hampshire Education Tax Credit",
    description:
      "New Hampshire has no individual income tax from 2025. Its Education Tax Credit for gifts to scholarship organizations applies to business taxes, and GiveCalc does not include it.",
  },
  AL: {
    title: "Alabama Itemized Deduction",
    description:
      "Alabama filers can deduct gifts if they itemize on the Alabama return, whether or not they itemize on the federal return. Alabama applies the federal charitable deduction limits, including the 0.5% floor from 2026, to Alabama adjusted gross income. A gift that lowers your federal tax can also shrink Alabama's deduction for federal income tax, which can reduce the Alabama savings or even raise your Alabama tax. GiveCalc does not include Alabama credits for gifts to certain organizations or funds.",
  },
  AR: {
    title: "Arkansas Itemized Deduction",
    description:
      "Arkansas filers can deduct gifts if they itemize on the Arkansas return, whether or not they itemize on the federal return. Arkansas follows the federal rules on gifts as they stood on January 1, 2019, so the 2026 federal 0.5% floor does not apply. From 2026, GiveCalc limits cash gifts to 50% of Arkansas adjusted gross income (AGI). The 2019 rules point to this limit, which the state has not confirmed. GiveCalc does not include Arkansas credits for gifts to certain organizations or funds.",
  },
  CA: {
    title: "California Itemized Deduction",
    description:
      "California filers can deduct gifts if they itemize on the California return, whether or not they itemize on the federal return. California does not apply the 2026 federal 0.5% floor, and it limits cash gifts to 50% of federal adjusted gross income (AGI). It reduces itemized deductions at higher incomes. GiveCalc does not include California credits for gifts to certain organizations or funds.",
  },
  DC: {
    title: "DC Itemized Deduction",
    description:
      "DC filers can deduct gifts only if they itemize on the federal return, and DC reduces itemized deductions by 5% of DC adjusted gross income (AGI) above $200,000 ($100,000 for married filing separately). Gifts count at the federal amount, after the 0.5% floor from 2026. DC leaves out state and local income taxes and makes federal itemizers itemize on the DC return too, so a gift that moves you from the federal standard deduction to itemizing can raise your DC tax. From 2026, DC law also follows a federal rule that trims itemized deductions for filers in the top federal tax bracket. GiveCalc does not apply that rule to DC tax, so it can overstate DC savings for filers with federal AGI above $640,600 ($768,700 for joint filers, $384,350 for married filing separately) in 2026.",
  },
  DE: {
    title: "Delaware Itemized Deduction",
    description:
      "Delaware filers can deduct gifts if they itemize on the Delaware return, whether or not they itemize on the federal return. GiveCalc applies the federal limits on gifts, including the 0.5% floor from 2026, which the state has not confirmed for filers who itemize only on the Delaware return. GiveCalc does not include Delaware credits for gifts to certain organizations or funds.",
  },
  GA: {
    title: "Georgia Itemized Deduction Match",
    description:
      "Georgia filers can deduct gifts only if they itemize on the federal return. GiveCalc counts gifts at the federal amount, after the 0.5% floor from 2026, which the state has not confirmed. The federal deduction for non-itemizers does not lower Georgia tax. GiveCalc does not include Georgia credits for gifts to certain organizations or funds.",
  },
  HI: {
    title: "Hawaii Charitable Deduction",
    description:
      "Hawaii filers can deduct gifts if they itemize on the Hawaii return, whether or not they itemize on the federal return. From 2026, GiveCalc counts itemized gifts only above 0.5% of Hawaii adjusted gross income, and filers who take Hawaii's standard deduction can deduct up to $1,000 of cash gifts ($2,000 for joint filers). Hawaii reduces itemized deductions at higher incomes.",
  },
  IA: {
    title: "Iowa Charitable Deduction",
    description:
      "Iowa taxes federal taxable income, so a federal charitable deduction generally lowers Iowa tax too. From 2026, that includes the federal deduction for non-itemizers. GiveCalc does not include Iowa credits for gifts to certain organizations or funds. It also leaves out Iowa's subtraction for gifts to the state's injured veterans grant program, which covers only amounts not deducted on the federal return.",
  },
  ID: {
    title: "Idaho Charitable Deduction",
    description:
      "Idaho filers can deduct gifts as part of their federal itemized deductions, less state and local income or sales taxes, when that total exceeds the standard deduction. From 2026, the federal deduction for non-itemizers generally lowers Idaho tax too. GiveCalc also counts it for federal itemizers who take Idaho's standard deduction, which the state has not confirmed. GiveCalc does not include Idaho credits for gifts to certain organizations or funds.",
  },
  KS: {
    title: "Kansas Itemized Deduction",
    description:
      "Kansas filers can deduct gifts if they itemize on the Kansas return, whether or not they itemize on the federal return. From 2026, GiveCalc counts only the part of their gifts above 0.5% of federal adjusted gross income. The state has not said whether Kansas itemizers who take the federal standard deduction should instead count their first $1,000 of gifts ($2,000 for joint filers). If so, GiveCalc can understate their savings on gifts of up to that amount plus 0.5% of their income, and overstate them on larger gifts. GiveCalc does not include Kansas credits for gifts to certain organizations or funds.",
  },
  KY: {
    title: "Kentucky Itemized Deduction",
    description:
      "Kentucky filers can deduct gifts if they itemize on the Kentucky return, whether or not they itemize on the federal return. Kentucky law follows the federal limits on gifts, including the 0.5% floor from 2026. GiveCalc does not include Kentucky credits for gifts to certain organizations or funds.",
  },
  MD: {
    title: "Maryland Itemized Deduction",
    description:
      "Maryland filers can generally deduct gifts only if they itemize on the federal return, and the deduction lowers county tax too. Maryland counts gifts at the federal amount, after the 0.5% floor from 2026, and reduces itemized deductions by 7.5% of federal adjusted gross income above $200,000 ($100,000 for married filing separately). Whether or not they itemize, filers can also subtract up to $1,000 of disposable diapers and children's or feminine hygiene products, or cash designated to buy them, given to qualifying charities. GiveCalc does not include this subtraction or Maryland credits for gifts to certain organizations or funds.",
  },
  ME: {
    title: "Maine Itemized Deduction",
    description:
      "Maine filers can deduct gifts only if they itemize on the federal return, and gifts count toward Maine's cap on itemized deductions other than medical and dental expenses ($37,100 in 2026). Gifts count at the federal amount, after the 0.5% floor from 2026. Maine leaves out state and local income or sales taxes, so a gift lowers Maine tax only once the remaining itemized deductions, gifts included, exceed Maine's standard deduction. The deduction also shrinks as income rises. In 2026, for single filers, it starts to shrink at $102,250 of Maine adjusted gross income and reaches zero at $177,250. The range is $153,400 to $265,900 for heads of household and $204,550 to $354,550 for joint filers.",
  },
  MN: {
    title: "Minnesota Reduced Itemized Deductions",
    description:
      "Minnesota filers can deduct gifts if they itemize on the Minnesota return, whether or not they itemize on the federal return. Filers who take Minnesota's standard deduction can instead subtract half of their gifts above $500. From 2026, only the part of your gifts above 1% of federal adjusted gross income (AGI) generally counts either way, in place of the federal 0.5% floor. Minnesota also reduces itemized deductions at higher incomes, starting at $244,400 of AGI in 2026 ($122,200 for married filing separately). GiveCalc does not include Minnesota credits for gifts to certain organizations or funds.",
  },
  MO: {
    title: "Missouri Itemized Deduction Match",
    description:
      "Missouri filers can deduct gifts only if they itemize on the federal return. Gifts count at the federal amount, after the 0.5% floor from 2026. Missouri takes state income tax out of itemized deductions and adds Social Security and Medicare taxes, so a gift lowers Missouri tax only once the adjusted total, gifts included, exceeds the standard deduction. A gift that lowers your federal tax can also shrink Missouri's deduction for federal income tax, which can reduce the Missouri savings or even raise your Missouri tax. GiveCalc does not include Missouri credits for gifts to certain organizations or funds.",
  },
  MT: {
    title: "Montana Charitable Deduction",
    description:
      "Montana taxes federal taxable income, so a federal charitable deduction generally lowers Montana tax too. From 2026, that includes the federal deduction for non-itemizers. Montana generally does not let itemizers deduct state income tax, so an itemized gift lowers Montana tax only once the remaining itemized deductions, gifts included, exceed the federal standard deduction. GiveCalc does not include Montana credits for gifts to certain organizations or funds.",
  },
  NC: {
    title: "North Carolina Itemized Deduction",
    description:
      "North Carolina filers can deduct gifts if they itemize on the North Carolina return, whether or not they itemize on the federal return. From 2026, GiveCalc counts only the part of their gifts above 0.5% of federal adjusted gross income. The state has not said whether North Carolina itemizers who take the federal standard deduction should instead count their first $1,000 of gifts ($2,000 for joint filers). If so, GiveCalc can understate their savings on gifts of up to that amount plus 0.5% of their income, and overstate them on larger gifts.",
  },
  ND: {
    title: "North Dakota Charitable Deduction",
    description:
      "North Dakota taxes federal taxable income, so a federal charitable deduction generally lowers North Dakota tax too. From 2026, that includes the federal deduction for non-itemizers. In 2026, North Dakota does not tax the first $49,575 of taxable income ($66,400 for heads of household, $82,800 for joint filers), so gifts save no North Dakota tax for filers below that. GiveCalc does not include North Dakota credits for gifts to certain organizations or funds.",
  },
  NE: {
    title: "Nebraska Itemized Deduction Match",
    description:
      "Nebraska filers can generally deduct gifts only if they itemize on the federal return. Gifts count at the federal amount, after the 0.5% floor from 2026. Nebraska leaves out state and local income taxes, so a gift lowers Nebraska tax only once the remaining itemized deductions, gifts included, exceed Nebraska's standard deduction. GiveCalc does not include Nebraska credits for gifts to certain organizations or funds. It also leaves out Nebraska's subtractions for gifts to the state's Give to Enable Support Cash Fund and Medical Debt Relief Fund, which cover only amounts not deducted on the federal return.",
  },
  NM: {
    title: "New Mexico Itemized Deduction",
    description:
      "New Mexico filers can deduct gifts only if they itemize on the federal return. Gifts count at the federal amount, after the 0.5% floor from 2026. New Mexico leaves out state and local income or sales taxes, so a gift lowers New Mexico tax only once the remaining itemized deductions, gifts included, exceed the federal standard deduction.",
  },
  NY: {
    title: "New York Itemized Deduction",
    description:
      "New York filers can deduct gifts if they itemize on the New York return, whether or not they itemize on the federal return. New York counts gifts at the federal amount, after the 0.5% floor from 2026. The state has not said whether New York itemizers who take the federal standard deduction should instead count their first $1,000 of gifts ($2,000 for joint filers). If so, GiveCalc can understate their savings on gifts of up to that amount plus 0.5% of their income, and overstate them on larger gifts. New York limits its itemized deductions at higher incomes. The limits begin above $100,000 of New York adjusted gross income (AGI) for single filers, $150,000 for heads of household and $200,000 for joint filers. Above $1 million, the itemized deduction is 50% of your allowable charitable deductions, plus any college tuition deduction. Above $10 million, the 50% becomes 25%. GiveCalc does not ask about college tuition, so it leaves that deduction out. GiveCalc does not include New York credits for gifts to certain organizations or funds.",
  },
  OR: {
    title: "Oregon Charitable Deduction",
    description:
      "Oregon filers can deduct gifts if they itemize on the Oregon return, whether or not they itemize on the federal return. From 2026, the federal 0.5% floor applies to itemized gifts, and filers who take the standard deduction on both returns can deduct up to $1,000 of cash gifts ($2,000 for joint filers). GiveCalc assumes that filers who itemize only on the Oregon return cannot claim that amount as well, which the state has not confirmed. A gift that lowers your federal tax can also shrink Oregon's subtraction for federal tax, which can reduce the Oregon savings or even raise your Oregon tax. GiveCalc does not include Oregon credits for gifts to certain organizations or funds.",
  },
  VA: {
    title: "Virginia Itemized Deduction",
    description:
      "Virginia filers can generally deduct gifts only if they itemize on the federal return, and Virginia reduces itemized deductions at higher incomes. Above about $500,000 of federal adjusted gross income, an error in how GiveCalc calculates that reduction can overstate Virginia savings by hundreds of dollars or more, or understate them if you also deduct mortgage interest or property tax. Gifts count at the federal amount, after the 0.5% floor from 2026. Virginia leaves out state and local income taxes and makes federal itemizers itemize on the Virginia return too, so a gift that moves you from the federal standard deduction to itemizing can raise your Virginia tax. GiveCalc does not include Virginia credits for gifts to certain organizations, or Virginia's separate deduction for gifts to its public school construction fund. None of these requires itemizing.",
  },
  SD: {
    title: "South Dakota Deduction",
    description:
      "South Dakota has no individual income tax, so a gift can lower only your federal tax.",
  },
  AK: {
    title: "Alaska Deduction",
    description:
      "Alaska has no individual income tax, so a gift can lower only your federal tax.",
  },
  FL: {
    title: "Florida Deduction",
    description:
      "Florida has no individual income tax, so a gift can lower only your federal tax.",
  },
  IL: {
    title: "Illinois Deduction",
    description:
      "Illinois allows no deduction for general charitable gifts, so they do not lower Illinois tax, whether or not you itemize. GiveCalc does not include Illinois's credits for certain gifts to community foundation endowments and affordable housing.",
  },
  IN: {
    title: "Indiana Deduction",
    description:
      "Indiana allows no deduction for general charitable gifts, so they do not lower Indiana tax, whether or not you itemize. GiveCalc does not include Indiana's credits for gifts to certain organizations.",
  },
  LA: {
    title: "Louisiana Deduction",
    description:
      "Louisiana allows no deduction for general charitable gifts, so they do not lower Louisiana tax, whether or not you itemize. GiveCalc does not include Louisiana's credits for gifts to certain organizations, such as school tuition organizations.",
  },
  MA: {
    title: "Massachusetts Charitable Deduction",
    description:
      "Massachusetts lets filers deduct charitable gifts from Part B income, which includes wages, whether or not they itemize on the federal return. The 2026 federal 0.5% floor and the federal caps for non-itemizers do not apply to it. From 2026, GiveCalc limits cash gifts to 50% of federal adjusted gross income (AGI). The federal rules Massachusetts follows point to this limit, which the state has not confirmed. GiveCalc does not include Massachusetts credits for gifts to certain organizations or funds.",
  },
  MI: {
    title: "Michigan Deduction",
    description:
      "Michigan allows no deduction for general charitable gifts, so they generally do not lower Michigan tax, whether or not you itemize. GiveCalc does not include Michigan's subtraction for gifts to the Michigan Education Trust's tuition fund.",
  },
  NV: {
    title: "Nevada",
    description:
      "Nevada has no individual income tax, so a gift can lower only your federal tax.",
  },
  NJ: {
    title: "New Jersey Deduction",
    description:
      "New Jersey allows no deduction for cash gifts to charity, so they do not lower New Jersey tax, whether or not you itemize. GiveCalc does not include New Jersey's credit for businesses that give to approved neighborhood projects.",
  },
  OH: {
    title: "Ohio Deduction",
    description:
      "Ohio allows no deduction for general charitable gifts, so they do not lower Ohio tax, whether or not you itemize. Its deduction of up to $750 per taxpayer for gifts to qualifying pregnancy resource centers and its scholarship-organization credit are not in GiveCalc.",
  },
  OK: {
    title: "Oklahoma Itemized Deduction",
    description:
      "Oklahoma filers can deduct gifts only if they itemize on the federal return. Oklahoma leaves out state income tax and makes federal itemizers itemize on the Oklahoma return too, so a gift that moves you from the federal standard deduction to itemizing can raise your Oklahoma tax. Gifts count at the federal amount, after the 0.5% floor from 2026, and do not count toward Oklahoma's $17,000 limit on itemized deductions. GiveCalc does not include Oklahoma credits for gifts to certain organizations or funds.",
  },
  PA: {
    title: "Pennsylvania Deduction",
    description:
      "Pennsylvania allows no deduction for general charitable gifts, so they do not lower Pennsylvania tax, whether or not you itemize. GiveCalc does not include Pennsylvania's credits for approved contributions by businesses.",
  },
  SC: {
    title: "South Carolina Deduction",
    description:
      "In 2025, South Carolina taxes federal taxable income but adds back state income tax and any property tax above $10,000. An itemized gift then lowers South Carolina tax only once the remaining itemized deductions, gifts included, exceed $15,000 ($22,500 for heads of household, $30,000 for joint filers), or more from age 65. From 2026, South Carolina starts from federal adjusted gross income and allows no deduction for gifts. GiveCalc does not include South Carolina's credits for gifts to certain organizations.",
  },
  TN: {
    title: "Tennessee Deduction",
    description:
      "Tennessee has no individual income tax, so a gift can lower only your federal tax.",
  },
  TX: {
    title: "Texas Deduction",
    description:
      "Texas has no individual income tax, so a gift can lower only your federal tax.",
  },
  UT: {
    title: "Utah Taxpayer Tax Credit",
    description:
      "Utah allows no deduction for gifts, but gifts can raise its taxpayer tax credit if you itemize on the federal return. Once you itemize, each extra dollar of gifts you deduct on the federal return, after all federal limits, adds six cents to the credit, before a reduction that grows with income. In 2026, that reduction can wipe out the credit for a single filer with about $100,000 of income. A small gift may then save no Utah tax, though a larger one can bring some of the credit back. The credit leaves out state income tax, so a gift that moves you from the federal standard deduction to itemizing can lower it and raise your Utah tax. GiveCalc does not include Utah credits for gifts to certain organizations or funds.",
  },
  WV: {
    title: "West Virginia Deduction",
    description:
      "West Virginia allows no deduction for general charitable gifts, so they generally do not lower West Virginia tax, whether or not you itemize. GiveCalc does not include West Virginia's credits for gifts, such as the one for gifts to certified Neighborhood Investment Program projects.",
  },
  WY: {
    title: "Wyoming Deduction",
    description:
      "Wyoming has no individual income tax, so a gift can lower only your federal tax.",
  },
  RI: {
    title: "Rhode Island Deduction",
    description:
      "Rhode Island allows no deduction for general charitable gifts, so they do not lower Rhode Island tax, whether or not you itemize.",
  },
  WI: {
    title: "Wisconsin Itemized Deduction Credit",
    description:
      "Wisconsin allows no itemized deductions. Instead, whether or not you itemize on the federal return, a nonrefundable credit equals 5% of qualifying itemized deductions, charitable gifts included, above the Wisconsin standard deduction, which shrinks to zero as income rises. The statute does not name heads of household, and GiveCalc gives them the credit too. The 2026 federal 0.5% floor does not apply to the credit, and cash gifts generally count up to 50% of adjusted gross income (AGI) from 2026. GiveCalc applies the pre-2018 limit on itemized deductions that returns for high incomes in Wisconsin in 2026. Filers who claim Wisconsin's subtraction of up to $24,000 of retirement income for people aged 67 or older ($48,000 for joint filers who are both that age) cannot claim the credit.",
  },
  WA: {
    title: "Washington Capital Gains Deduction",
    description:
      "Washington has no individual income tax in 2026, but it taxes certain long-term capital gains above $290,000. If you owe that tax for 2026, you can deduct the part of your total qualifying gifts for the year above $290,000, up to $116,000. Gifts qualify if they go to organizations described in section 170(c) of the Internal Revenue Code that are principally directed and managed in Washington. GiveCalc assumes every gift you enter qualifies.",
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
