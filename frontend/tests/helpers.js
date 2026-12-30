import { vi } from "vitest";

// Stands in for the backend. Routes look like "GET /api/bugs": body, or [status, body].
export function fakeServer(routes) {
  const calls = [];
  vi.stubGlobal("fetch", vi.fn(async (url, { method = "GET", body } = {}) => {
    const key = `${method} ${url.split("?")[0]}`;
    calls.push({ key, url, body: body && JSON.parse(body) });
    const found = routes[key];
    if (found === undefined) throw new Error(`No fake answer for ${key}`);
    const answer = typeof found === "function" ? found(url) : found;
    const [status, data] = Array.isArray(answer) && typeof answer[0] === "number" ? answer : [200, answer];
    return { ok: status < 300, status, json: async () => data };
  }));
  return calls;
}

export const BUG = {
  id: 1, error_text: "KeyError: 'id'", fix_text: "Use dict.get()", language: "Python", tags: ["dict"],
  notes: "", links: [], box: 2, next_review_date: "2027-01-04", favourite: false,
};
