import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, formatDate, peek } from "../api.js";

export default function Dashboard({ user }) {
  const [stats, setStats] = useState(() => peek("/dashboard") ?? null);
  const [error, setError] = useState("");

  useEffect(() => {
    api("/dashboard").then(setStats).catch((err) => setError(err.message));
  }, []);

  if (!stats) {
    return error ? <p className="alert" role="alert">{error}</p> : <p className="muted">Loading…</p>;
  }

  const { streak, due, total } = stats;
  const days = (n) => `${n} day${n === 1 ? "" : "s"}`;
  const headline = due
    ? `${due} bug${due === 1 ? " is" : "s are"} ready to review`
    : total ? "You are up to date" : "Save your first bug";
  const streakNote = streak.reviewed_today
    ? "Reviewed today. Come back tomorrow to keep it going."
    : streak.current ? "Review one bug today to keep your streak." : "Review a bug to start a streak.";

  return (
    <>
      {error && <p className="alert" role="alert">{error}</p>}
      <p className="muted hello">Hello, {user.username}</p>
      <div className="title-row">
        <h1>{headline}</h1>
        <Link className="button" to={due ? "/review" : "/bugs"}>
          {due ? "Start review" : total ? "Open journal" : "Add a bug"}
        </Link>
      </div>

      <section className="card">
        <h2>Leitner boxes</h2>
        <ol className="track">
          {stats.boxes.map(({ box, days: every, count }) => (
            <li key={box} className={`${count ? "filled" : ""} ${box === 5 ? "mastered" : ""}`}>
              <span>Box {box}</span>
              <strong>{count}</strong>
              <small>every {days(every)}</small>
            </li>
          ))}
        </ol>
        <p className="muted">Remembered moves a bug right. Forgot sends it back to box 1.</p>
      </section>

      <div className="split">
        <section className="card streak">
          <h2>Review streak</h2>
          <p className="big"><strong>{streak.current}</strong> day{streak.current === 1 ? "" : "s"}</p>
          <ul className="days">
            {streak.days.map((day) => (
              <li key={day.date} className={day.count ? "on" : ""}
                title={`${formatDate(day.date)}: ${day.count} review${day.count === 1 ? "" : "s"}`}>
                <span className="sr-only">{formatDate(day.date)}: {day.count} reviews</span>
              </li>
            ))}
          </ul>
          <p className="muted">Last 14 days. Best streak: {days(streak.best)}.</p>
          <p>{streakNote}</p>
        </section>

        <section className="card">
          <h2>Totals</h2>
          <dl>
            <div><dt>Bugs saved</dt><dd>{total}</dd></div>
            <div><dt>Due today</dt><dd className={due ? "blue" : "green"}>{due}</dd></div>
            <div><dt>Reviews done</dt><dd>{stats.reviews}</dd></div>
            <div><dt>Recall rate</dt><dd className="green">{stats.recall === null ? "None yet" : `${stats.recall}%`}</dd></div>
          </dl>
        </section>
      </div>
    </>
  );
}
