// Keeps an unfinished bug in memory, so switching screens does not lose it.
let draft = null; // { form, initial, editingId }
let owner = null;

export const readDraft = () => draft;
export const saveDraft = (next) => {
  draft = next;
};
export const hasChanges = (current = draft) =>
  !!current && JSON.stringify(current.form) !== JSON.stringify(current.initial);

// Never show one person's text to the next person who logs in.
export function keepDraftFor(username) {
  if (owner !== username) draft = null;
  owner = username;
}

// The browser asks before a refresh or closed tab throws the text away.
window.addEventListener("beforeunload", (event) => {
  if (hasChanges()) event.preventDefault();
});
