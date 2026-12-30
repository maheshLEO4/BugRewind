import { useState } from "react";
import { api } from "../api.js";
import Icon from "./Icon.jsx";

export default function FavouriteButton({ bug, onChange, onError }) {
  const [busy, setBusy] = useState(false);

  async function toggle() {
    setBusy(true);
    try {
      onChange(await api(`/bugs/${bug.id}/favourite`, { method: "PUT", body: { favourite: !bug.favourite } }));
    } catch (err) {
      onError(err.message);
    }
    setBusy(false);
  }

  return (
    <button type="button" className={`star ${bug.favourite ? "on" : ""}`} onClick={toggle} disabled={busy}
      aria-pressed={bug.favourite} aria-label="Favourite" title={bug.favourite ? "Remove favourite" : "Add favourite"}>
      <Icon name="star" filled={bug.favourite} />
    </button>
  );
}
