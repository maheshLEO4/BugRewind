import { useEffect, useState } from "react";
import { Link, NavLink, Navigate, Route, Routes, useLocation } from "react-router-dom";
import { api, setLoggedOutHandler } from "./api.js";
import Icon from "./components/Icon.jsx";
import Account from "./pages/Account.jsx";
import ForgotPassword from "./pages/ForgotPassword.jsx";
import { hasChanges, keepDraftFor, saveDraft } from "./draft.js";
import AuthForm from "./pages/AuthForm.jsx";
import Bugs from "./pages/Bugs.jsx";
import EmailAction from "./pages/EmailAction.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Help from "./pages/Help.jsx";
import Review from "./pages/Review.jsx";

export default function App() {
  const [user, setUser] = useState(undefined); // undefined = still checking
  const [error, setError] = useState("");
  const { pathname } = useLocation();

  useEffect(() => {
    setLoggedOutHandler(() => setUser(null));
    api("/me")
      .then((data) => (data.user ? login(data.user) : setUser(null)))
      .catch((err) => setError(err.message));
  }, []);

  function login(next) {
    keepDraftFor(next.username);
    setUser(next);
  }

  async function logout() {
    if (hasChanges() && !window.confirm("You have an unsaved bug. Log out and discard it?")) return;
    try {
      await api("/logout", { method: "POST" });
      saveDraft(null);
      setUser(null);
    } catch (err) {
      setError(err.message);
    }
  }

  if (user === undefined) {
    return <main>{error ? <p className="alert">{error}</p> : <p className="muted">Loading…</p>}</main>;
  }

  const brand = (
    <Link className="brand" to="/">
      <Icon name="rewind" />
      <span>Bug<em>Rewind</em></span>
    </Link>
  );

  if (pathname === "/email") {
    return (
      <main className="auth">
        <div className="intro">{brand}</div>
        <EmailAction />
      </main>
    );
  }

  if (!user) {
    return (
      <main className="auth">
        <div className="intro">
          {brand}
          <p>Save the errors you fix, then recall the fixes before you forget them.</p>
        </div>
        {error && <p className="alert" role="alert">{error}</p>}
        <Routes>
          <Route path="/login" element={<AuthForm key="login" onLogin={login} />} />
          <Route path="/register" element={<AuthForm key="register" register onLogin={login} />} />
          <Route path="/forgot" element={<ForgotPassword />} />
          <Route path="*" element={<Navigate to="/login" replace />} />
        </Routes>
      </main>
    );
  }

  return (
    <div className="shell">
      <header>
        {brand}
        <nav>
          <NavLink to="/" end><Icon name="home" />Dashboard</NavLink>
          <NavLink to="/bugs"><Icon name="journal" />Journal</NavLink>
          <NavLink to="/review"><Icon name="rewind" />Review</NavLink>
          <NavLink to="/account"><Icon name="user" />Account</NavLink>
          <NavLink to="/help"><Icon name="help" />Help</NavLink>
          <button className="logout" onClick={logout}><Icon name="logout" />Log out</button>
        </nav>
      </header>
      <main>
        {error && <p className="alert" role="alert">{error}</p>}
        <Routes>
          <Route path="/" element={<Dashboard user={user} />} />
          <Route path="/bugs" element={<Bugs />} />
          <Route path="/review" element={<Review key="queue" />} />
          <Route path="/review/:id" element={<Review key="one" />} />
          <Route path="/account" element={<Account user={user} onUser={setUser} onLogout={logout} />} />
          <Route path="/help" element={<Help />} />
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </main>
    </div>
  );
}
