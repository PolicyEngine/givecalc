import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, it, vi } from "vitest";
import Faq from "../faq/Faq";
import Header from "../Header";

afterEach(() => window.history.replaceState(null, "", "/"));

it("jumps to the questions without losing the household in the address", () => {
  window.history.replaceState(null, "", "/#amount=5000&income=77777&state=TX");
  const scroll = vi.fn();
  Element.prototype.scrollIntoView = scroll;
  render(<><Header /><Faq /></>);
  expect(fireEvent.click(screen.getByRole("link", { name: "Questions" }))).toBe(false);
  expect(scroll).toHaveBeenCalledTimes(1);
  expect(screen.getByRole("heading", { name: "Questions" })).toHaveFocus();
  expect(window.location.hash).toBe("#amount=5000&income=77777&state=TX");
});
