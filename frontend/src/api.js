// One place for every call to the backend.
let csrf = "";
let onLoggedOut = () => {};

export function setLoggedOutHandler(handler) {
  onLoggedOut = handler;
}

// The last answer to each read, held in memory only, so a screen can show it while fetching again.
const cache = new Map();
let version = 0;

export const peek = (path) => cache.get(path);

function forget() {
  cache.clear();
  version += 1; // reads already on their way must not be stored
}

export async function api(path, { method = "GET", body } = {}) {
  if (method !== "GET") forget();
  const startedAt = version;
  let response;
  try {
    response = await fetch(`/api${path}`, {
      method,
      headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
      body: body && JSON.stringify(body),
    });
  } catch {
    throw new Error("Cannot reach the server. Check that it is running.");
  }

  const data = response.status === 204 ? null : await response.json().catch(() => null);
  if (method !== "GET" || response.status === 401) forget();
  else if (response.ok && startedAt === version) cache.set(path, data);
  if (!response.ok) {
    if (response.status === 401 && path !== "/login") onLoggedOut();
    throw new Error(data?.detail || "Something went wrong. Please try again.");
  }
  if (data?.csrf) csrf = data.csrf;
  return data;
}

// "2027-01-04" -> "4 Jan 2027", without time zone shifts.
export function formatDate(iso) {
  const [year, month, day] = iso.split("-").map(Number);
  return new Date(year, month - 1, day).toLocaleDateString("en-GB", {
    day: "numeric",
    month: "short",
    year: "numeric",
  });
}

// The server sends its local time without a zone, which the browser reads as local time.
export function formatDateTime(iso) {
  return new Date(iso).toLocaleString("en-GB", {
    day: "numeric", month: "short", year: "numeric", hour: "2-digit", minute: "2-digit",
  });
}
