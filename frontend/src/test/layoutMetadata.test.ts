import { describe, expect, it, vi } from "vitest";

vi.mock("@policyengine/ui-kit/layout", () => ({ PolicyEngineShell: () => null }));
vi.mock("@policyengine/ui-kit/styles.css", () => ({}));
vi.mock("policyengine-household-wizard/styles.css", () => ({}));

import { metadata } from "../app/layout";

describe("link preview tags", () => {
  it("gives social sites a title, description and large image", () => {
    const { title, description, openGraph, twitter } = metadata;
    for (const tags of [openGraph, twitter]) {
      expect(tags).toMatchObject({ title, description });
    }
    expect(openGraph).toMatchObject({
      url: "https://www.policyengine.org/us/givecalc",
      images: [{ width: 1200, height: 630 }],
    });
    expect(twitter).toMatchObject({
      card: "summary_large_image",
      images: [expect.stringMatching(/^https:\/\/www\.policyengine\.org\//)],
    });
  });
});
