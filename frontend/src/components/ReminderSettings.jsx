import { useEffect, useState } from "react";
import { api, peek } from "../api.js";

export default function ReminderSettings() {
  const [setting, setSetting] = useState(() => peek("/reminders") ?? null);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const load = () => api("/reminders").then(setSetting).catch((err) => setError(err.message));

  useEffect(() => {
    load();
    // Refresh after the confirmation link is used in another tab.
    window.addEventListener("focus", load);
    return () => window.removeEventListener("focus", load);
  }, []);

  async function save(enabled) {
    setBusy(true);
    setNotice("");
    setError("");
    try {
      const data = await api("/reminders", { method: "POST", body: { enabled } });
      setSetting(data);
      if (!enabled) setNotice("Email reminders are off.");
      else if (!data.confirmed) setNotice("Check your inbox and confirm your email.");
      else setNotice("Email reminders are on.");
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  if (!setting) {
    return <li className="setting">{error ? <p className="alert" role="alert">{error}</p> : <p>Loading…</p>}</li>;
  }
  const { available, email, enabled, confirmed } = setting;
  const state = !enabled ? "Off" : confirmed ? "On" : "Waiting for confirmation";

  return (
    <li className="setting">
      <div>
        <h3>Email reminders <span className={`pill${enabled && confirmed ? " on" : ""}`}>{state}</span></h3>
        <p>One email on days when bugs are due, sent to {email}.</p>
        {!available && <p>Email is not set up on this server yet.</p>}
      </div>
      <div className="buttons">
        {(!enabled || !confirmed) && (
          <button onClick={() => save(true)} disabled={busy || !available}>
            {enabled ? "Send email again" : "Turn on"}
          </button>
        )}
        {enabled && <button className="secondary" onClick={() => save(false)} disabled={busy}>Turn off</button>}
      </div>
      {notice && <p className="success" role="status">{notice}</p>}
      {error && <p className="alert" role="alert">{error}</p>}
    </li>
  );
}
