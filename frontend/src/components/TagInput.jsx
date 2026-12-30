import Icon from "./Icon.jsx";

const MAX = 8;

export function addTags(tags, text) {
  const next = [...tags];
  for (const name of text.split(",").map((part) => part.trim().slice(0, 50))) {
    const exists = next.some((tag) => tag.toLowerCase() === name.toLowerCase());
    if (name && !exists && next.length < MAX) next.push(name);
  }
  return next;
}

// Press Enter or type a comma to add a tag.
export default function TagInput({ tags, draft, suggestions, onChange }) {
  const commit = (text) => onChange(addTags(tags, text), "");

  return (
    <div className="tag-input">
      <label>
        Tags (press Enter or comma, up to {MAX})
        <input value={draft} list="tag-list" placeholder="import" disabled={tags.length >= MAX}
          onChange={(e) => (e.target.value.includes(",") ? commit(e.target.value) : onChange(tags, e.target.value))}
          onKeyDown={(e) => {
            if (e.key === "Enter" && draft.trim()) {
              e.preventDefault();
              commit(draft);
            }
          }} />
      </label>
      <datalist id="tag-list">{suggestions.map((value) => <option key={value} value={value} />)}</datalist>
      {tags.length > 0 && (
        <p className="meta">
          {tags.map((tag) => (
            <button type="button" className="pill remove" key={tag} aria-label={`Remove tag ${tag}`}
              onClick={() => onChange(tags.filter((other) => other !== tag), draft)}>
              {tag}<Icon name="close" />
            </button>
          ))}
        </p>
      )}
    </div>
  );
}
