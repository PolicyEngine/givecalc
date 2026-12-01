import { describe, it, expect, vi } from "vitest";
import { fetchHeadlineFirst, type FullStatus } from "../headlineFirst";

function deferred<T>() {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((res, rej) => {
    resolve = res;
    reject = rej;
  });
  return { promise, resolve, reject };
}

function steps(overrides = {}) {
  const log: string[] = [];
  return {
    log,
    steps: {
      fetchHeadline: vi.fn(async () => {
        log.push("fetch headline");
        return "headline";
      }),
      fetchFull: vi.fn(async () => {
        log.push("fetch full");
        return "full";
      }),
      storeHeadline: vi.fn((h: string) => log.push(`store ${h}`)),
      storeFull: vi.fn((f: string) => log.push(`store ${f}`)),
      storeFullStatus: vi.fn((status: FullStatus) =>
        log.push(`store status ${status}`),
      ),
      showHeadline: vi.fn((h: string) => log.push(`show ${h}`)),
      showFull: vi.fn((f: string) => log.push(`show ${f}`)),
      showFullStatus: vi.fn((status: FullStatus) =>
        log.push(`show status ${status}`),
      ),
      isCurrent: () => true,
      ...overrides,
    },
  };
}

describe("fetchHeadlineFirst", () => {
  it("shows the headline before it asks for the curve", async () => {
    const { log, steps: s } = steps();
    await fetchHeadlineFirst(s);
    expect(log).toEqual([
      "fetch headline",
      "store headline",
      "show headline",
      "store status loading",
      "show status loading",
      "fetch full",
      "store full",
      "show full",
      "store status null",
      "show status null",
    ]);
  });

  it("shows the headline while the curve is still loading", async () => {
    const full = deferred<string>();
    const { steps: s } = steps({ fetchFull: vi.fn(() => full.promise) });
    const done = fetchHeadlineFirst(s);
    await vi.waitFor(() => expect(s.fetchFull).toHaveBeenCalled());
    expect(s.showHeadline).toHaveBeenCalledWith("headline");
    expect(s.showFull).not.toHaveBeenCalled();
    full.resolve("full");
    await done;
    expect(s.showFull).toHaveBeenCalledWith("full");
  });

  it("reuses a cached headline and fetches only the curve", async () => {
    const { steps: s } = steps({ cachedHeadline: "cached" });
    await fetchHeadlineFirst(s);
    expect(s.fetchHeadline).not.toHaveBeenCalled();
    expect(s.storeHeadline).not.toHaveBeenCalled();
    expect(s.showHeadline).toHaveBeenCalledWith("cached");
    expect(s.showFull).toHaveBeenCalledWith("full");
  });

  it("stores but does not show results for a form that has changed", async () => {
    const { steps: s } = steps({ isCurrent: () => false });
    await fetchHeadlineFirst(s);
    expect(s.storeHeadline).toHaveBeenCalledWith("headline");
    expect(s.storeFull).toHaveBeenCalledWith("full");
    expect(s.showHeadline).not.toHaveBeenCalled();
    expect(s.showFull).not.toHaveBeenCalled();
    expect(s.storeFullStatus).toHaveBeenLastCalledWith(null);
    expect(s.showFullStatus).not.toHaveBeenCalled();
  });

  it("can skip the curve for a form that has moved on", async () => {
    const { steps: s, log } = steps({ isCurrent: () => false, skipStaleFull: true });
    await fetchHeadlineFirst(s);
    expect(log).toEqual(["fetch headline", "store headline"]);
  });

  it("still fetches the curve with skipStaleFull while the form is current", async () => {
    const { steps: s } = steps({ skipStaleFull: true });
    await fetchHeadlineFirst(s);
    expect(s.showFull).toHaveBeenCalledWith("full");
  });

  it("stores a failed curve for its own request, shown only if current", async () => {
    let current = true;
    const full = deferred<string>();
    const { steps: s } = steps({
      fetchFull: vi.fn(() => full.promise),
      isCurrent: () => current,
    });
    const done = fetchHeadlineFirst(s);
    await vi.waitFor(() => expect(s.fetchFull).toHaveBeenCalled());
    expect(s.showFullStatus).toHaveBeenLastCalledWith("loading");
    current = false; // the user moves to another form
    full.reject(new Error("curve failed"));
    await expect(done).rejects.toThrow("curve failed");
    expect(s.storeFullStatus).toHaveBeenLastCalledWith("failed");
    expect(s.showFullStatus).toHaveBeenCalledTimes(1);
  });

  it("asks for no curve when the headline fails", async () => {
    const { steps: s } = steps({
      fetchHeadline: vi.fn(async () => {
        throw new Error("headline failed");
      }),
    });
    await expect(fetchHeadlineFirst(s)).rejects.toThrow("headline failed");
    expect(s.fetchFull).not.toHaveBeenCalled();
    expect(s.showHeadline).not.toHaveBeenCalled();
  });

  it("keeps the headline on screen when the curve fails", async () => {
    const { steps: s } = steps({
      fetchFull: vi.fn(async () => {
        throw new Error("curve failed");
      }),
    });
    await expect(fetchHeadlineFirst(s)).rejects.toThrow("curve failed");
    expect(s.showHeadline).toHaveBeenCalledWith("headline");
    expect(s.storeFull).not.toHaveBeenCalled();
    expect(s.showFull).not.toHaveBeenCalled();
    expect(s.showFullStatus).toHaveBeenLastCalledWith("failed");
  });
});
