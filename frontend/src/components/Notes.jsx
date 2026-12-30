import Icon from "./Icon.jsx";

// Notes and links saved with a bug.
export default function Notes({ bug }) {
  if (!bug.notes && bug.links.length === 0) return null;
  return (
    <div className="notes">
      {bug.notes && <p className="note">{bug.notes}</p>}
      {bug.links.length > 0 && (
        <ul>
          {bug.links.map((link) => (
            <li key={link}><a className="button secondary small" href={link} target="_blank" rel="noopener noreferrer" title={link}>
                <Icon name="external" />{new URL(link).hostname}
              </a></li>
          ))}
        </ul>
      )}
    </div>
  );
}
