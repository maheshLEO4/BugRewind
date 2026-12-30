import { useEffect, useState } from "react";
import { api } from "../api.js";
import ReminderSettings from "../components/ReminderSettings.jsx";
import SettingRow from "../components/SettingRow.jsx";

const PASSWORD = { type: "password", autoComplete: "current-password" };

export default function Account({ user, onUser, onLogout }) {
  const [open, setOpen] = useState(null); // only one form is open at a time
  const [saved, setSaved] = useState({ row: null, text: "" });

  const row = (name) => ({
    open: open === name,
    notice: saved.row === name ? saved.text : "",
    onOpen: () => {
      setOpen(name);
      setSaved({ row: null, text: "" });
    },
    onClose: () => setOpen(null),
  });

  function done(name, text) {
    setOpen(null);
    setSaved({ row: name, text });
  }

  async function saveProfile(name, values, text) {
    const data = await api("/profile", {
      method: "POST",
      body: { username: user.username, email: user.email, ...values },
    });
    onUser(data.user);
    done(name, text);
  }

  async function savePassword(values) {
    if (values.new_password !== values.repeat) throw new Error("The new passwords do not match.");
    await api("/password", {
      method: "POST",
      body: { current_password: values.current_password, new_password: values.new_password },
    });
    done("password", "Password changed. Other devices have been logged out.");
  }

  return (
    <div className="account">
      <div className="title-row"><h1>Account</h1></div>

      <h2>Profile</h2>
      <ul className="card settings">
        <SettingRow
          {...row("username")}
          label="Username"
          value={user.username}
          action="Edit"
          save="Save username"
          fields={[
            {
              name: "username", label: "New username", initial: user.username,
              minLength: 3, maxLength: 32, pattern: "[A-Za-z0-9_]+", autoComplete: "username",
            },
            { name: "current_password", label: "Current password", ...PASSWORD },
          ]}
          onSave={(values) => saveProfile("username", values, "Username saved.")}
        />
        <SettingRow
          {...row("email")}
          label="Email"
          value={user.email}
          action="Change"
          save="Save email"
          fields={[
            { name: "email", label: "New email", type: "email", initial: user.email, autoComplete: "email" },
            { name: "current_password", label: "Current password", ...PASSWORD },
          ]}
          onSave={(values) => saveProfile("email", values, "Email saved. Turn reminders on to confirm it.")}
        />
      </ul>

      <h2>Security</h2>
      <ul className="card settings">
        <SettingRow
          {...row("password")}
          label="Password"
          value="••••••••"
          action="Change"
          save="Change password"
          fields={[
            { name: "current_password", label: "Current password", ...PASSWORD },
            { name: "new_password", label: "New password (8+ characters)", type: "password", minLength: 8, autoComplete: "new-password" },
            { name: "repeat", label: "Repeat new password", type: "password", autoComplete: "new-password" },
          ]}
          onSave={savePassword}
        />
      </ul>

      <h2>Notifications</h2>
      <ul className="card settings">
        {/* Reloads when the email changes. */}
        <ReminderSettings key={user.email} />
      </ul>

      <h2>Session</h2>
      <ul className="card settings">
        <li className="setting">
          <div>
            <h3>Log out</h3>
            <p>End your session on this device.</p>
          </div>
          <button className="secondary danger" onClick={onLogout}>Log out</button>
        </li>
      </ul>
    </div>
  );
}
