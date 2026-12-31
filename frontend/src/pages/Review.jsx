import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, formatDate, peek } from "../api.js";
import BoxMeter from "../components/BoxMeter.jsx";
import Code from "../components/Code.jsx";
import FavouriteButton from "../components/FavouriteButton.jsx";
import Notes from "../components/Notes.jsx";

// "/review" works through due bugs. "/review/:id" reviews one chosen bug.
export default function Review() {
  const { id } = useParams();
  const [queue, setQueue] = useState(null);
  const [revealed, setRevealed] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const path = id ? `/review/${id}` : "/review";
  const load = () => api(path).then(setQueue);

  useEffect(() => {
    setQueue(peek(path) ?? null); // show the last copy while fetching again
    setNotice("");
    setError("");
    load().catch((err) => setError(err.message));
  }, [id]);

  // Hide the solution again only when a different bug appears.
  useEffect(() => {
    setRevealed(false);
  }, [queue?.bug?.id]);

  async function answer(result) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const bug = await api(`/review/${queue.bug.id}`, { method: "POST", body: { result } });
      setNotice(`Moved to box ${bug.box}. Next review on ${formatDate(bug.next_review_date)}.`);
    } catch (err) {
      setError(err.message);
    }
    // Reload either way, so an already reviewed bug does not stay on screen.
    setRevealed(false);
    await load().catch((err) => setError(err.message));
    setBusy(false);
  }

  const bug = queue?.bug;
  const canRecord = !id || queue?.can_record;

  return (
    <>
      <div className="title-row">
        <h1>{id ? "Review now" : "Review"}</h1>
        {id ? <Link className="button secondary" to="/bugs">Back to journal</Link>
          : queue?.due_count > 0 && <span className="pill">{queue.due_count} due</span>}
      </div>
      {notice && <p className="success" role="status">{notice}</p>}
      {error && <p className="alert" role="alert">{error}</p>}
      {!queue && !error && <p className="muted">Loading…</p>}

      {bug && (
        <article className="card review">
          <div className="bug-head">
            <p className="meta">
              {bug.language && <span className="pill lang">{bug.language}</span>}
              {bug.tags.map((tag) => <span className="pill" key={tag}>{tag}</span>)}
              <BoxMeter box={bug.box} />
            </p>
            <FavouriteButton bug={bug} onError={setError}
              onChange={(updated) => setQueue({ ...queue, bug: updated })} />
          </div>
          <pre className="error">{bug.error_text}</pre>
          {!revealed ? (
            <div className="recall">
              <p>How would you fix this? Recall it before you look.</p>
              <button onClick={() => setRevealed(true)}>Reveal solution</button>
            </div>
          ) : (
            <>
              <Code text={bug.fix_text} language={bug.language} />
              <Notes bug={bug} />
              {canRecord ? (
                <div className="actions">
                  <button className="good" onClick={() => answer("remembered")} disabled={busy}>Remembered</button>
                  <button className="secondary" onClick={() => answer("forgot")} disabled={busy}>Forgot</button>
                </div>
              ) : (
                <p className="muted">
                  You already reviewed this today, so practising again does not change its box.
                </p>
              )}
            </>
          )}
        </article>
      )}

      {!id && queue && !bug && (
        <div className="card empty">
          <p className="green">Nothing is due today.</p>
          {queue.upcoming ? (
            <>
              <p className="muted">Next review: {formatDate(queue.upcoming)}</p>
              <Link className="button secondary" to="/bugs">Pick a bug to practise</Link>
            </>
          ) : (
            <Link className="button" to="/bugs">Add your first bug</Link>
          )}
        </div>
      )}
    </>
  );
}
