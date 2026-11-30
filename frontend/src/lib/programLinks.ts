/**
 * Official pages for the state programs in taxPrograms.ts whose amounts or
 * eligible organizations GiveCalc leaves to the state.
 */

export interface ProgramLink {
  label: string;
  href: string;
}

export const PROGRAM_LINKS: Record<string, ProgramLink[]> = {
  AZ: [
    {
      label: "Arizona's charitable tax credits: caps and certified organizations",
      href: "https://azdor.gov/tax-credits/credits-contributions-qcos-and-qfcos",
    },
  ],
  MS: [
    {
      label:
        "Mississippi's charitable tax credits: caps, certified organizations and how to apply",
      href: "https://www.dor.ms.gov/forms-resources/incentives-credits/charitable-credits/qco-qfcco",
    },
  ],
  NH: [
    {
      label:
        "New Hampshire's education tax credit: cap, approved organizations and how to apply",
      href: "https://www.revenue.nh.gov/taxes-glance/tax-credit-programs/nh-education-tax-credit-program",
    },
    {
      label: "New Hampshire's education tax credit law (RSA 77-G)",
      href: "https://gc.nh.gov/rsa/html/V/77-G/77-G-mrg.htm",
    },
  ],
  WA: [
    {
      label: "Washington's capital gains tax amounts by year",
      href: "https://dor.wa.gov/taxes-rates/other-taxes/capital-gains-tax/do-you-owe-capital-gains-tax",
    },
    {
      label: "Washington's charitable deduction law (RCW 82.87.080)",
      href: "https://app.leg.wa.gov/rcw/default.aspx?cite=82.87.080",
    },
  ],
};
