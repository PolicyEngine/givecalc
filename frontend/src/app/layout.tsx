import { PolicyEngineShell } from "@policyengine/ui-kit/layout";
import "@policyengine/ui-kit/styles.css";
import "policyengine-household-wizard/styles.css";

import type { Metadata, Viewport } from 'next';
import './globals.css';
const TITLE = 'GiveCalc - Charitable Donation Tax Calculator';
const DESCRIPTION =
  'Calculate how charitable giving affects your taxes. Powered by PolicyEngine.';
const PAGE_URL = 'https://www.policyengine.org/us/givecalc';
// "GiveCalc by PolicyEngine" on teal, 1200 by 630, served by policyengine.org.
const IMAGE =
  'https://www.policyengine.org/assets/posts/us-giving-tuesday-2025/cover.webp';

export const metadata: Metadata = {
  title: TITLE,
  description: DESCRIPTION,
  // Pages reached from here must not get the household in the address.
  referrer: 'strict-origin',
  authors: [{ name: 'PolicyEngine' }],
  // The card that social sites and chat apps show for a link.
  openGraph: {
    type: 'website',
    url: PAGE_URL,
    siteName: 'PolicyEngine',
    title: TITLE,
    description: DESCRIPTION,
    images: [
      { url: IMAGE, width: 1200, height: 630, alt: 'GiveCalc by PolicyEngine' },
    ],
  },
  twitter: {
    card: 'summary_large_image',
    title: TITLE,
    description: DESCRIPTION,
    images: [IMAGE],
  },
  icons: {
    icon: `${process.env.NEXT_PUBLIC_BASE_PATH || ""}/favicon.svg`,
  },
};

export const viewport: Viewport = {
  themeColor: '#319795',
  width: 'device-width',
  initialScale: 1,
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <body>
        <PolicyEngineShell country="us" headerProps={{ countries: [] }}>
        {children}
              </PolicyEngineShell>
      </body>
    </html>
  );
}
