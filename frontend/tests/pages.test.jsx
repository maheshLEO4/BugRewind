import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../src/api.js";
import App from "../src/App.jsx";
import { saveDraft } from "../src/draft.js";
import Account from "../src/pages/Account.jsx";
import AuthForm from "../src/pages/AuthForm.jsx";
import Bugs from "../src/pages/Bugs.jsx";
import Dashboard from "../src/pages/Dashboard.jsx";
import EmailAction from "../src/pages/EmailAction.jsx";
import ForgotPassword from "../src/pages/ForgotPassword.jsx";
import Help from "../src/pages/Help.jsx";
import Review from "../src/pages/Review.jsx";
import { BUG, fakeServer } from "./helpers.js";

const USER = { username: "asha", email: "asha@example.com" };
const show = (element, at = "/", path = "*") =>
  render(<MemoryRouter initialEntries={[at]}><Routes><Route path={path} element={element} /></Routes></MemoryRouter>);

const JOURNAL = {
  "GET /api/bugs": { items: [BUG], total: 1 },
  "GET /api/bugs/filters": { languages: ["Python"], tags: ["dict"], total: 1 },
};

beforeEach(async () => {
  // Start each test with an empty cache and no unsaved bug.
  fakeServer({ "POST /api/reset": {} });
  await api("/reset", { method: "POST" });
  saveDraft(null);
});

describe("pages", () => {
  it("asks a visitor to log in", async () => {
    fakeServer({ "GET /api/me": { user: null, csrf: "t" } });
    render(<MemoryRouter><App /></MemoryRouter>);
    expect(await screen.findByRole("heading", { name: "Log in" })).toBeInTheDocument();
  });

  it("logs in", async () => {
    fakeServer({ "POST /api/login": { user: USER, csrf: "t" } });
    const onLogin = vi.fn();
    show(<AuthForm onLogin={onLogin} />);
    await userEvent.type(screen.getByLabelText("Username or email"), "asha");
    await userEvent.type(screen.getByLabelText("Password"), "password123");
    await userEvent.click(screen.getByRole("button", { name: "Log in" }));
    expect(onLogin).toHaveBeenCalledWith(USER);
  });

  it("asks for a reset link", async () => {
    fakeServer({ "POST /api/password/forgot": { message: "Check your inbox." } });
    show(<ForgotPassword />);
    await userEvent.type(screen.getByLabelText("Email on your account"), USER.email);
    await userEvent.click(screen.getByRole("button", { name: "Send reset link" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Check your inbox.");
  });

  it("only sends a new password when both entries match", async () => {
    const calls = fakeServer({ "POST /api/password/reset": { message: "Password changed." } });
    show(<EmailAction />, "/email#reset=abc", "/email");
    await userEvent.type(screen.getByLabelText("New password (8+ characters)"), "password123");
    await userEvent.type(screen.getByLabelText("Repeat new password"), "password124");
    await userEvent.click(screen.getByRole("button", { name: "Save new password" }));
    expect(screen.getByRole("alert")).toHaveTextContent("do not match");
    expect(calls).toHaveLength(0);
  });

  it("confirms reminders only when the button is pressed", async () => {
    const calls = fakeServer({ "POST /api/email/confirm": { message: "Email reminders are on." } });
    show(<EmailAction />, "/email#confirm=abc", "/email");
    expect(calls).toHaveLength(0);
    await userEvent.click(screen.getByRole("button", { name: "Yes, send me reminders" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Email reminders are on.");
  });

  it("shows the dashboard", async () => {
    fakeServer({
      "GET /api/dashboard": {
        total: 1, due: 1, reviews: 0, recall: null, boxes: [{ box: 1, days: 1, count: 1 }],
        streak: { current: 0, best: 0, reviewed_today: false, days: [] },
      },
    });
    show(<Dashboard user={USER} />);
    expect(await screen.findByRole("heading", { name: "1 bug is ready to review" })).toBeInTheDocument();
  });

  it("lists bugs", async () => {
    fakeServer(JOURNAL);
    show(<Bugs />);
    expect(await screen.findByText("KeyError: 'id'")).toBeInTheDocument();
  });

  it("asks before discarding a typed bug", async () => {
    fakeServer(JOURNAL);
    const confirm = vi.spyOn(window, "confirm").mockReturnValue(false);
    show(<Bugs />);
    await userEvent.click(await screen.findByRole("button", { name: "Add bug" }));
    await userEvent.type(screen.getByLabelText("Error"), "half typed");
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(confirm).toHaveBeenCalled();
    expect(screen.getByLabelText("Error")).toHaveValue("half typed");
  });

  it("hides the fix until asked, then records the answer", async () => {
    const calls = fakeServer({
      "GET /api/review": { bug: BUG, due_count: 1, upcoming: null },
      "POST /api/review/1": { ...BUG, box: 3 },
    });
    show(<Review />);
    await userEvent.click(await screen.findByRole("button", { name: "Reveal solution" }));
    await userEvent.click(screen.getByRole("button", { name: "Remembered" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Moved to box 3");
    expect(calls.find((call) => call.key === "POST /api/review/1").body).toEqual({ result: "remembered" });
  });

  it("shows the last review card at once on the next visit", async () => {
    fakeServer({ "GET /api/review": { bug: BUG, due_count: 1, upcoming: null } });
    const first = show(<Review />);
    await screen.findByText("KeyError: 'id'");
    first.unmount();
    vi.stubGlobal("fetch", vi.fn(() => new Promise(() => {}))); // the server never answers
    show(<Review />);
    expect(screen.getByText("KeyError: 'id'")).toBeInTheDocument();
  });

  it("offers one button for each account setting", async () => {
    fakeServer({ "GET /api/reminders": { available: true, email: USER.email, enabled: false, confirmed: false } });
    show(<Account user={USER} onUser={() => {}} onLogout={() => {}} />);
    expect(await screen.findByRole("button", { name: "Turn on" })).toBeInTheDocument();
    for (const name of ["Edit username", "Change email", "Change password", "Log out"]) {
      expect(screen.getByRole("button", { name })).toBeInTheDocument();
    }
  });

  it("has a help page", () => {
    show(<Help />);
    expect(screen.getByText("What if I forget my password?")).toBeInTheDocument();
  });
});
