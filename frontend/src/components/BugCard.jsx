import { useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDate, formatDateTime } from "../api.js";
import BoxMeter from "./BoxMeter.jsx";
import Code from "./Code.jsx";
import FavouriteButton from "./FavouriteButton.jsx";
import Icon from "./Icon.jsx";
import Notes from "./Notes.jsx";

export default function BugCard({ bug, onChange, onEdit, onDelete, onError }) {
  const [history, setHistory] = useState(null); // null = closed
  const [loading, setLoading] = useState(false);

  async function toggleHistory() {
    if (history) return setHistory(null);
    setLoading(true);
    try {
      setHistory(await api(`/bugs/${bug.id}/history`));
    } catch (err) {
      onError(err.message);
    }
    setLoading(false);
  }

  return (
    <article className="card bug">
      <div className="bug-head">
        <p className="meta">
          {bug.language && <span className="pill lang">{bug.language}</span>}
          {bug.tags.map((tag) => <span className="pill" key={tag}>{tag}</span>)}
        </p>
        <FavouriteButton bug={bug} onChange={onChange} onError={onError} />
      </div>
      <pre className="error">{bug.error_text}</pre>
      <details>
        <summary>{bug.notes || bug.links.length ? "Show fix and notes" : "Show fix"}</summary>
        <Code text={bug.fix_text} language={bug.language} />
        <Notes bug={bug} />
      </details>
      <div className="bug-foot">
        <p className="meta">
          <BoxMeter box={bug.box} />
          <span>Next review {formatDate(bug.next_review_date)}</span>
        </p>
        <div className="tools">
          <Link className="button small" to={`/review/${bug.id}`}><Icon name="rewind" />Review now</Link>
          <button className="ghost small" onClick={toggleHistory} aria-expanded={!!history} disabled={loading}>
            <Icon name="history" />History
          </button>
          <button className="ghost small" onClick={() => onEdit(bug)}><Icon name="edit" />Edit</button>
          <button className="ghost small danger" onClick={() => onDelete(bug)}><Icon name="trash" />Delete</button>
        </div>
      </div>
      {history && (
        history.length === 0 ? <p className="muted history">Not reviewed yet.</p> : (
          <ol className="history">
            {history.map((entry) => (
              <li key={entry.id} className={entry.result}>
                <strong>{entry.result === "remembered" ? "Remembered" : "Forgot"}</strong>
                <span>Box {entry.previous_box} to {entry.new_box}</span>
                <time>{formatDateTime(entry.reviewed_at)}</time>
              </li>
            ))}
          </ol>
        )
      )}
    </article>
  );
}
