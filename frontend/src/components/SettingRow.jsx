import { useState } from "react";

// One account setting: its current value and a button that opens a form to change it.
export default function SettingRow({ label, value, action, save, fields, notice, open, onOpen, onClose, onSave }) {
  return (
    <li className="setting">
      <div>
        <h3>{label}</h3>
        <p>{value}</p>
      </div>
      {!open && (
        <button className="secondary" onClick={onOpen} aria-label={`${action} ${label.toLowerCase()}`}>
          {action}
        </button>
      )}
      {notice && <p className="success" role="status">{notice}</p>}
      {open && <SettingForm fields={fields} save={save} onSave={onSave} onClose={onClose} />}
    </li>
  );
}

// Mounted only while open, so typed passwords are forgotten when it closes.
function SettingForm({ fields, save, onSave, onClose }) {
  const [values, setValues] = useState(() =>
    Object.fromEntries(fields.map((field) => [field.name, field.initial ?? ""])));
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event) {
    event.preventDefault();
    setBusy(true);
    setError("");
    try {
      await onSave(values);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit}>
      {error && <p className="alert" role="alert">{error}</p>}
      {fields.map(({ label, initial, ...input }, index) => (
        <label key={input.name}>
          {label}
          <input
            {...input}
            required
            autoFocus={index === 0}
            value={values[input.name]}
            onChange={(e) => setValues({ ...values, [input.name]: e.target.value })}
          />
        </label>
      ))}
      <div className="actions">
        <button disabled={busy}>{save}</button>
        <button type="button" className="secondary" onClick={onClose} disabled={busy}>Cancel</button>
      </div>
    </form>
  );
}
