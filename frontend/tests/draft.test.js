import { describe, expect, it } from "vitest";
import { hasChanges, keepDraftFor, readDraft, saveDraft } from "../src/draft.js";

describe("unsaved bug", () => {
  const draft = { form: { error_text: "half" }, initial: { error_text: "" }, editingId: null };

  it("notices changes", () => {
    saveDraft(draft);
    expect(hasChanges()).toBe(true);
    saveDraft({ ...draft, form: draft.initial });
    expect(hasChanges()).toBe(false);
  });

  it("is never handed to a different user", () => {
    keepDraftFor("asha");
    saveDraft(draft);
    keepDraftFor("asha");
    expect(readDraft()).toBe(draft);
    keepDraftFor("ravi");
    expect(readDraft()).toBeNull();
  });
});
