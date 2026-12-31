import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../api.js";

export default function AuthForm({ register = false, onLogin }) {
  const [form, setForm] = useState({ username: "", email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const navigate = useNavigate();

  const bind = (name) => ({
    name,
    value: form[name],
    onChange: (e) => setForm({ ...form, [name]: e.target.value }),
    required: true,
  });

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      const data = await api(register ? "/register" : "/login", { method: "POST", body: form });
      navigate("/", { replace: true });
      onLogin(data.user);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <section className="card narrow">
      <h1>{register ? "Create account" : "Log in"}</h1>
      {error && <p className="alert" role="alert">{error}</p>}
      <form onSubmit={submit}>
        <label>
          {register ? "Username" : "Username or email"}
          <input {...bind("username")} autoComplete="username" maxLength={register ? 32 : 254} />
        </label>
        {register && (
          <label>
            Email
            <input {...bind("email")} type="email" autoComplete="email" />
          </label>
        )}
        <label>
          {register ? "Password (8+ characters)" : "Password"}
          <input
            {...bind("password")}
            type="password"
            minLength={register ? 8 : undefined}
            autoComplete={register ? "new-password" : "current-password"}
          />
        </label>
        <button className="block" disabled={busy}>{register ? "Register" : "Log in"}</button>
      </form>
      {!register && <Link className="button secondary block forgot" to="/forgot">Forgot password?</Link>}
      <p className="muted switch">{register ? "Already registered?" : "No account?"}</p>
      <Link className="button secondary block" to={register ? "/login" : "/register"}>
        {register ? "Log in" : "Create account"}
      </Link>
    </section>
  );
}
