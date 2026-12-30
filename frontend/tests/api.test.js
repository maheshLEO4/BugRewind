import { describe, expect, it, vi } from "vitest";
import { api, formatDate, peek, setLoggedOutHandler } from "../src/api.js";
import { fakeServer } from "./helpers.js";

describe("api", () => {
  it("remembers reads and forgets them after any change", async () => {
    fakeServer({ "GET /api/dashboard": { total: 1 }, "POST /api/bugs": {} });
    await api("/dashboard");
    expect(peek("/dashboard")).toEqual({ total: 1 });
    await api("/bugs", { method: "POST", body: {} });
    expect(peek("/dashboard")).toBeUndefined();
  });

  it("forgets everything and reports when the session has ended", async () => {
    const loggedOut = vi.fn();
    setLoggedOutHandler(loggedOut);
    fakeServer({ "GET /api/dashboard": { total: 1 }, "GET /api/review": [401, { detail: "Please log in." }] });
    await api("/dashboard");
    await expect(api("/review")).rejects.toThrow("Please log in.");
    expect(loggedOut).toHaveBeenCalled();
    expect(peek("/dashboard")).toBeUndefined();
  });

  it("explains an unreachable server", async () => {
    vi.stubGlobal("fetch", vi.fn(async () => { throw new TypeError("offline"); }));
    await expect(api("/me")).rejects.toThrow("Cannot reach the server");
  });

  it("formats dates without shifting the day", () => {
    expect(formatDate("2027-01-04")).toBe("4 Jan 2027");
  });
});
