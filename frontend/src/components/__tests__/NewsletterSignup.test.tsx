/**
 * The sign-up sends Mailchimp an email address and the calculator used, and
 * nothing about the household.
 */

import { afterEach, describe, expect, it } from "vitest";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import NewsletterSignup from "../NewsletterSignup";

afterEach(cleanup);

function form(): HTMLFormElement {
  return screen
    .getByRole("button", { name: "Subscribe" })
    .closest("form") as HTMLFormElement;
}

describe("NewsletterSignup", () => {
  it.each([
    ["us", "United States of America"],
    ["uk", "United Kingdom"],
  ] as const)("sends only the address, country and tag (%s)", async (country, name) => {
    render(<NewsletterSignup country={country} />);
    await userEvent.type(
      screen.getByRole("textbox", { name: "Email address" }),
      "donor@example.org",
    );
    // The button has no name, so clicking it adds nothing.
    expect(screen.getByRole("button", { name: "Subscribe" })).not.toHaveAttribute("name");
    expect(Object.fromEntries(new FormData(form()))).toEqual({
      EMAIL: "donor@example.org",
      COUNTRY: name,
      tags: "4512356",
      b_e5ad35332666289a0f48013c5_71ed1f89d8: "",
    });
  });

  it("posts to PolicyEngine's list in a new tab that can't reach this page", () => {
    render(<NewsletterSignup country="us" />);
    // PolicyEngine's list, and no f_id: with one, Mailchimp drops the country.
    expect(form().action).toBe(
      "https://policyengine.us5.list-manage.com/subscribe/post?u=e5ad35332666289a0f48013c5&id=71ed1f89d8",
    );
    expect(form().method).toBe("post");
    expect(form().target).toBe("_blank");
    expect(form().getAttribute("rel")).toContain("noopener");
  });

  it("asks for a valid address and signs nobody up by default", async () => {
    render(<NewsletterSignup country="us" />);
    const email = screen.getByRole<HTMLInputElement>("textbox", {
      name: "Email address",
    });
    expect(email.value).toBe("");
    expect(form().checkValidity()).toBe(false);
    await userEvent.type(email, "donor");
    expect(form().checkValidity()).toBe(false);
    await userEvent.type(email, "@example.org");
    expect(form().checkValidity()).toBe(true);
  });
});
