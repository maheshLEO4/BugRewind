import { useState } from "react";
import { useLocation } from "react-router-dom";
import { api } from "../api.js";

// Opened from a link in an email. Nothing changes until the person presses the button,
// so mail scanners that open links cannot confirm anyone.
export default function EmailAction() {
  const hash = new URLSearchParams(useLocation().hash.slice(1));
  const reset = hash.get("reset");
  return reset ? <NewPassword token={reset} /> : <Confirm token={hash.get("confirm")} />;
}

function Confirm({ token }) {
  const [done, setDone] = useState("");
  const [error, setError] = useState(token ? "" : "This link is incomplete.");
  const [busy, setBusy] = useState(false);

  async function confirm() {
    setBusy(true);
    setError("");
    try {
      const data = await api("/email/confirm", { method: "POST", body: { token } });
      setDone(data.message);
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  return (
    <section className="card narrow">
      <h1>Confirm reminders</h1>
      {error && <p className="alert" role="alert">{error}</p>}
      {done ? <p className="success" role="status">{done}</p> : token && (
        <button className="block" onClick={confirm} disabled={busy}>Yes, send me reminders</button>
      )}
      {/* A full page load, so the app picks up the current login. */}
      <a className="button secondary block open-app" href="/">Open BugRewind</a>
    </section>
  );
}

function NewPassword({ token }) {
  const [form, setForm] = useState({ password: "", repeat: "" });
  const [done, setDone] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    if (form.password !== form.repeat) return setError("The passwords do not match.");
    setBusy(true);
    setError("");
    try {
      const data = await api("/password/reset", { method: "POST", body: { token, new_password: form.password } });
      setDone(data.message);
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  const bind = (name) => ({
    type: "password",
    required: true,
    minLength: 8,
    autoComplete: "new-password",
    value: form[name],
    onChange: (e) => setForm({ ...form, [name]: e.target.value }),
  });

  return (
    <section className="card narrow">
      <h1>Choose a new password</h1>
      {error && <p className="alert" role="alert">{error}</p>}
      {done ? <p className="success" role="status">{done}</p> : (
        <form onSubmit={submit}>
          <label>
            New password (8+ characters)
            <input {...bind("password")} autoFocus />
          </label>
          <label>
            Repeat new password
            <input {...bind("repeat")} />
          </label>
          <button className="block" disabled={busy}>Save new password</button>
        </form>
      )}
      <a className="button secondary block open-app" href="/">Open BugRewind</a>
    </section>
  );
}
