import { Link } from "react-router-dom";
import Icon from "../components/Icon.jsx";

const SCHEDULE = [[1, "1 day"], [2, "3 days"], [3, "7 days"], [4, "14 days"], [5, "30 days"]];

const SECTIONS = [
  ["/", "home", "Dashboard", "See what is due and track your progress"],
  ["/bugs", "journal", "Journal", "Add, find and manage your bugs"],
  ["/review", "rewind", "Review", "Practise the bugs that are due today"],
  ["/account", "user", "Account", "Name, email, password and reminders"],
];

const QUESTIONS = [
  ["Saving bugs", [
    ["Which errors should I save?",
      "Save errors that took you a while to solve, or that you have met more than once. A quick typo is usually not worth saving."],
    ["What should I write in Error and Fix?",
      "In Error, paste the exact message and say what you were doing. In Fix, write the cause and the solution, with the code that worked."],
    ["Is it safe to paste code and logs?",
      "Remove passwords, API keys, tokens and personal data first. The app saves exactly what you paste."],
    ["How do I find a fix I saved earlier?",
      "Search in the Journal. It looks through errors, fixes, notes, tags and languages. You can also filter and sort the list."],
  ]],
  ["Reviewing", [
    ["When should I press Remembered?",
      "Only if you could have applied the fix without looking. If you needed the answer, press Forgot so the bug returns tomorrow."],
    ["What if I miss a few days?",
      "Nothing is lost. Due bugs wait for you in Review and keep their boxes. Only your streak starts again."],
    ["Can I practise before a bug is due?",
      "Yes. Press Review now in the Journal. It changes the box like a normal review, and an early review counts once a day."],
    ["I pressed the wrong answer. Can I undo it?",
      "No. The bug follows your answer, so it will move up again as you remember it."],
  ]],
  ["Your account", [
    ["What if I forget my password?",
      "Press Forgot password? on the login page. We email a link that works once, for 30 minutes."],
  ]],
  ["Email reminders", [
    ["How do I get reminders by email?",
      "Turn them on in Account, then confirm from the email we send. You get at most one email a day, only when bugs are due."],
    ["How do I stop the emails?",
      "Open Account and press Turn off under Email reminders."],
  ]],
  ["Managing bugs", [
    ["Does editing a bug reset its schedule?",
      "No. Its box, review date and history stay the same."],
    ["Can I get a deleted bug back?",
      "No. Deleting removes the bug and its review history permanently."],
  ]],
];

export default function Help() {
  return (
    <>
      <div className="title-row">
        <div>
          <h1>Help</h1>
          <p className="muted">Save a fixed error once. BugRewind reminds you of it until you remember it.</p>
        </div>
      </div>

      <h2 className="section-title">How it works</h2>
      <ol className="guide">
        <li className="card">
          <h3><span>1</span>Save the bug</h3>
          <p>After fixing an error, save the error message and your solution.</p>
          <Link className="button small" to="/bugs"><Icon name="plus" />Go to Journal</Link>
        </li>
        <li className="card">
          <h3><span>2</span>Review when due</h3>
          <p>Read the error, think of the solution, then reveal it. New bugs are due the next day.</p>
          <Link className="button small" to="/review"><Icon name="rewind" />Go to Review</Link>
        </li>
        <li className="card">
          <h3><span>3</span>Give your answer</h3>
          <p><strong className="green">Remembered:</strong> the bug moves up one box and returns later.</p>
          <p><strong className="red">Forgot:</strong> it goes back to box 1 and returns tomorrow.</p>
        </li>
      </ol>

      <section className="card">
        <h2>How long until a bug returns</h2>
        <ol className="track schedule">
          {SCHEDULE.map(([box, wait]) => (
            <li key={box} className={`filled ${box === 5 ? "mastered" : ""}`}>
              <span>Box {box}</span>
              <strong>{wait}</strong>
            </li>
          ))}
        </ol>
        <p className="muted">The better you know a fix, the less often you see it.</p>
      </section>

      <h2 className="section-title">Go to</h2>
      <nav className="tiles" aria-label="App sections">
        {SECTIONS.map(([path, icon, name, text]) => (
          <Link className="tile" key={name} to={path}>
            <Icon name={icon} />
            <span><strong>{name}</strong><small>{text}</small></span>
          </Link>
        ))}
      </nav>

      <h2 className="section-title">Common questions</h2>
      {QUESTIONS.map(([group, items]) => (
        <section key={group}>
          <h3 className="faq-group">{group}</h3>
          {items.map(([question, answer]) => (
            <details className="faq" name="faq" key={question}>
              <summary>{question}<Icon name="chevron" /></summary>
              <p>{answer}</p>
            </details>
          ))}
        </section>
      ))}
    </>
  );
}
