import { useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../api.js";

export default function ForgotPassword() {
  const [email, setEmail] = useState("");
  const [done, setDone] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await api("/password/forgot", { method: "POST", body: { email } });
      setDone(data.message);
    } catch (err) {
      setError(err.message);
    }
    setBusy(false);
  }

  return (
    <section className="card narrow">
      <h1>Reset password</h1>
      {error && <p className="alert" role="alert">{error}</p>}
      {done ? <p className="success" role="status">{done}</p> : (
        <form onSubmit={submit}>
          <label>
            Email on your account
            <input type="email" required autoFocus autoComplete="email" value={email}
              onChange={(e) => setEmail(e.target.value)} />
          </label>
          <button className="block" disabled={busy}>Send reset link</button>
        </form>
      )}
      <Link className="button secondary block open-app" to="/login">Back to log in</Link>
    </section>
  );
}
