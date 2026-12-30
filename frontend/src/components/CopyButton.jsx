import { useState } from "react";
import Icon from "./Icon.jsx";

export default function CopyButton({ text, label = "Copy" }) {
  const [state, setState] = useState("");

  async function copy() {
    try {
      await navigator.clipboard.writeText(text);
      setState("Copied");
    } catch {
      setState("Select and copy"); // the browser blocks copying on plain HTTP sites
    }
    setTimeout(() => setState(""), 2000);
  }

  return (
    <button type="button" className="copy" onClick={copy}>
      <Icon name="copy" />
      <span aria-live="polite">{state || label}</span>
    </button>
  );
}
