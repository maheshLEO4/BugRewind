import { useEffect, useRef, useState } from "react";
import { useSearchParams } from "react-router-dom";
import { api, peek } from "../api.js";
import BugCard from "../components/BugCard.jsx";
import Icon from "../components/Icon.jsx";
import TagInput, { addTags } from "../components/TagInput.jsx";
import { hasChanges, readDraft, saveDraft } from "../draft.js";

const EMPTY = { error_text: "", fix_text: "", language: "", tags: [], draft: "", notes: "", links: "" };

export default function Bugs() {
  const [params, setParams] = useSearchParams();
  const [bugs, setBugs] = useState(null);
  const [total, setTotal] = useState(0);
  const [options, setOptions] = useState({ languages: [], tags: [], total: 0 });
  const [search, setSearch] = useState(params.get("q") || "");
  const [form, setForm] = useState(() => readDraft()?.form ?? null); // null = closed
  const [editingId, setEditingId] = useState(() => readDraft()?.editingId ?? null);
  const [initial, setInitial] = useState(() => readDraft()?.initial ?? null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);
  const request = useRef(0); // ignores slow answers to an older search

  const query = params.toString();
  const filtered = [...params.keys()].some((name) => name !== "sort");

  async function load(offset = 0) {
    const id = ++request.current;
    const path = `/bugs?offset=${offset}${query && `&${query}`}`;
    const show = (page, filters) => {
      setBugs((shown) => (offset ? [...shown, ...page.items] : page.items));
      setTotal(page.total);
      setOptions(filters);
    };
    // Show what we had last time while the fresh copy is on its way.
    if (!offset && peek(path) && peek("/bugs/filters")) show(peek(path), peek("/bugs/filters"));
    const [page, filters] = await Promise.all([api(path), api("/bugs/filters")]);
    if (id !== request.current) return;
    show(page, filters);
  }

  useEffect(() => {
    saveDraft(form ? { form, initial, editingId } : null);
  }, [form, initial, editingId]);

  const mayDiscard = () =>
    !hasChanges(form && { form, initial }) || window.confirm("Discard your unsaved changes?");

  const fail = (err) => setError(err.message);

  useEffect(() => {
    setError("");
    load().catch(fail);
  }, [query]);

  function setFilter(name, value) {
    const next = new URLSearchParams(params);
    if (value) next.set(name, value);
    else next.delete(name);
    setParams(next, { replace: true });
  }

  // Keep the box in step when the address changes, such as clicking Journal again.
  const urlSearch = params.get("q") || "";
  useEffect(() => {
    setSearch(urlSearch);
  }, [urlSearch]);

  // Search shortly after typing stops.
  useEffect(() => {
    if (search === (params.get("q") || "")) return undefined;
    const timer = setTimeout(() => setFilter("q", search), 300);
    return () => clearTimeout(timer);
  }, [search, query]);

  function open(bug) {
    if (!mayDiscard()) return;
    let next = EMPTY;
    if (bug) {
      const { error_text, fix_text, language, tags, notes, links } = bug;
      next = { error_text, fix_text, language, tags, draft: "", notes, links: links.join("\n") };
    }
    setForm(next);
    setInitial(next);
    setEditingId(bug?.id ?? null);
    setError("");
    setNotice("");
    window.scrollTo({ top: 0, behavior: "smooth" });
  }

  const close = () => {
    saveDraft(null); // also when saving finishes after the screen was left
    setForm(null);
    setEditingId(null);
  };

  const bind = (name) => ({
    value: form[name],
    onChange: (e) => setForm({ ...form, [name]: e.target.value }),
  });

  async function run(action, message) {
    setBusy(true);
    setError("");
    setNotice("");
    try {
      await action();
      setNotice(message);
    } catch (err) {
      fail(err);
    }
    setBusy(false);
  }

  function save(event) {
    event.preventDefault();
    run(async () => {
      const path = editingId ? `/bugs/${editingId}` : "/bugs";
      const { draft, links, tags, ...rest } = form;
      // A tag still being typed counts too.
      const body = { ...rest, tags: addTags(tags, draft), links: links.split(/\s+/).filter(Boolean) };
      await api(path, { method: editingId ? "PUT" : "POST", body });
      close();
      await load();
    }, editingId ? "Bug updated." : "Bug saved. First review is tomorrow.");
  }

  function remove(bug) {
    if (!window.confirm("Delete this bug and its review history?")) return;
    run(async () => {
      await api(`/bugs/${bug.id}`, { method: "DELETE" });
      if (bug.id === editingId) close();
      await load();
    }, "Bug deleted.");
  }

  function change(updated) {
    if (params.get("favourite") && !updated.favourite) return load().catch(fail);
    setBugs((shown) => shown.map((bug) => (bug.id === updated.id ? updated : bug)));
  }

  return (
    <>
      <div className="title-row">
        <h1>Journal</h1>
        {!form && <button onClick={() => open()}><Icon name="plus" />Add bug</button>}
      </div>

      {notice && <p className="success" role="status">{notice}</p>}
      {error && <p className="alert" role="alert">{error}</p>}

      {form && (
        <section className="card editor">
          <h2>{editingId ? "Edit bug" : "Add a bug"}</h2>
          <form onSubmit={save}>
            <label>
              Error
              <textarea {...bind("error_text")} rows={3} maxLength={10000} required autoFocus
                placeholder="Paste the error message or describe the bug" />
            </label>
            <label>
              Fix
              <textarea {...bind("fix_text")} rows={6} maxLength={10000} required
                placeholder="What solved it, and why. Put code between ``` lines to colour it." />
            </label>
            <label>
              Language
              <input {...bind("language")} maxLength={50} list="languages" placeholder="Python" />
            </label>
            <datalist id="languages">{options.languages.map((v) => <option key={v} value={v} />)}</datalist>
            <TagInput tags={form.tags} draft={form.draft} suggestions={options.tags}
              onChange={(tags, draft) => setForm({ ...form, tags, draft })} />
            <label>
              Notes (optional)
              <textarea {...bind("notes")} rows={3} maxLength={5000} placeholder="Anything else worth remembering" />
            </label>
            <label>
              Links (optional, one per line)
              <textarea {...bind("links")} rows={2} placeholder="https://" />
            </label>
            <div className="actions">
              <button disabled={busy}>{editingId ? "Save changes" : "Save bug"}</button>
              <button type="button" className="secondary" onClick={() => mayDiscard() && close()}>Cancel</button>
            </div>
          </form>
        </section>
      )}

      <div className="toolbar" role="search">
        <span className="search">
          <Icon name="search" />
          <input type="search" aria-label="Search bugs" placeholder="Search errors, fixes, tags"
            value={search} maxLength={100} onChange={(e) => setSearch(e.target.value)} />
        </span>
        <select aria-label="Language" value={params.get("language") || ""}
          onChange={(e) => setFilter("language", e.target.value)}>
          <option value="">All languages</option>
          {options.languages.map((v) => <option key={v}>{v}</option>)}
        </select>
        <select aria-label="Tag" value={params.get("tag") || ""} onChange={(e) => setFilter("tag", e.target.value)}>
          <option value="">All tags</option>
          {options.tags.map((v) => <option key={v}>{v}</option>)}
        </select>
        <select aria-label="Sort by" value={params.get("sort") || "newest"}
          onChange={(e) => setFilter("sort", e.target.value === "newest" ? "" : e.target.value)}>
          <option value="newest">Newest first</option>
          <option value="oldest">Oldest first</option>
          <option value="due">Due first</option>
          <option value="box">Lowest box first</option>
        </select>
        <button className={`secondary toggle ${params.get("favourite") ? "on" : ""}`}
          aria-pressed={!!params.get("favourite")}
          onClick={() => setFilter("favourite", params.get("favourite") ? "" : "true")}>
          <Icon name="star" filled={!!params.get("favourite")} />Favourites
        </button>
      </div>

      {bugs && (
        <p className="muted count">
          {filtered ? `${total} of ${options.total} bugs` : `${total} bug${total === 1 ? "" : "s"}`}
          {filtered && (
            <button className="secondary small" onClick={() => {
              setSearch("");
              setParams(params.get("sort") ? { sort: params.get("sort") } : {}, { replace: true });
            }}>
              Clear filters
            </button>
          )}
        </p>
      )}

      {!bugs && !error && <p className="muted">Loading…</p>}
      {bugs && total === 0 && (
        <div className="card empty">
          <p>{filtered ? "No bugs match these filters." : "Add the last error that slowed you down."}</p>
        </div>
      )}
      {bugs?.map((bug) => (
        <BugCard key={bug.id} bug={bug} onChange={change} onEdit={open} onDelete={remove} onError={setError} />
      ))}
      {bugs && bugs.length < total && (
        <button className="secondary" disabled={busy} onClick={() => run(() => load(bugs.length), "")}>
          Load more
        </button>
      )}
    </>
  );
}
