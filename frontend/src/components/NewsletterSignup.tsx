/**
 * Newsletter sign-up under the results.
 *
 * A plain form post to Mailchimp's own page. policyengine.org's footer runs a
 * script from Mailchimp instead, but a script on this page could read the
 * household in the address.
 */

/**
 * PolicyEngine's list. The footer's address also has an f_id; with it,
 * Mailchimp signs people up but drops the country.
 */
export const SUBSCRIBE_URL =
  "https://policyengine.us5.list-manage.com/subscribe/post?u=e5ad35332666289a0f48013c5&id=71ed1f89d8";

/** Mailchimp's tag "GiveCalc sign-up". */
const TAG = "4512356";

/** Mailchimp's names for the countries. UK newsletters go to one of them. */
const COUNTRY = {
  us: "United States of America",
  uk: "United Kingdom",
} as const;

export default function NewsletterSignup({ country }: { country: "us" | "uk" }) {
  return (
    <section
      aria-labelledby="newsletter-heading"
      className="bg-white rounded-xl shadow-lg shadow-gray-200/50 p-6 border border-gray-100"
    >
      <h3
        id="newsletter-heading"
        className="text-lg font-semibold text-gray-900"
      >
        Get PolicyEngine&apos;s newsletter
      </h3>
      <p className="text-gray-600 mt-1">
        We email our latest research and tools. You can unsubscribe with the
        link in any email.
      </p>
      <form
        action={SUBSCRIBE_URL}
        method="post"
        target="_blank"
        rel="noopener noreferrer"
        className="mt-4"
      >
        <label
          htmlFor="newsletter-email"
          className="block text-sm font-medium text-gray-700 mb-1"
        >
          Email address
        </label>
        <div className="flex flex-col sm:flex-row gap-3">
          <input
            id="newsletter-email"
            name="EMAIL"
            type="email"
            autoComplete="email"
            required
            aria-describedby="newsletter-note"
            className="flex-1 min-w-0 rounded-md border border-gray-500 px-3 py-2 text-base text-gray-900 focus:outline-none focus:ring-2 focus:ring-primary-500 focus:border-primary-500"
          />
          <button
            type="submit"
            aria-describedby="newsletter-note"
            className="rounded-md bg-primary-600 px-5 py-2 font-medium text-white hover:bg-primary-700 focus:outline-none focus-visible:ring-2 focus-visible:ring-primary-500 focus-visible:ring-offset-2"
          >
            Subscribe
          </button>
        </div>
        <input type="hidden" name="COUNTRY" value={COUNTRY[country]} />
        <input type="hidden" name="tags" value={TAG} />
        {/* Mailchimp drops a sign-up that fills this in, as bots do. */}
        <div hidden>
          <input
            type="text"
            name="b_e5ad35332666289a0f48013c5_71ed1f89d8"
            tabIndex={-1}
            autoComplete="off"
            aria-hidden="true"
            defaultValue=""
          />
        </div>
      </form>
      <p id="newsletter-note" className="text-xs text-gray-500 mt-3">
        When you subscribe, your browser opens Mailchimp, which sends our
        newsletter, in a new tab. Mailchimp gets your email address and whether
        you used the US or UK calculator, and none of your answers or results.
      </p>
    </section>
  );
}
