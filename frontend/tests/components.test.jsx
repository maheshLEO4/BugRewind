import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import BoxMeter from "../src/components/BoxMeter.jsx";
import Code from "../src/components/Code.jsx";
import CopyButton from "../src/components/CopyButton.jsx";
import FavouriteButton from "../src/components/FavouriteButton.jsx";
import Notes from "../src/components/Notes.jsx";
import SettingRow from "../src/components/SettingRow.jsx";
import TagInput, { addTags } from "../src/components/TagInput.jsx";
import { BUG, fakeServer } from "./helpers.js";

describe("components", () => {
  it("shows the box", () => {
    render(<BoxMeter box={3} />);
    expect(screen.getByRole("img", { name: "Box 3 of 5" })).toBeInTheDocument();
  });

  it("never turns a saved fix into real HTML", () => {
    const { container } = render(<Code text={'<img src=x onerror="alert(1)">'} language="html" />);
    expect(container.querySelector("img")).toBeNull();
  });

  it("colours fenced code and keeps the prose", () => {
    const { container } = render(<Code text={"Use this:\n```python\nx = None\n```"} language="" />);
    expect(screen.getByText("Use this:")).toBeInTheDocument();
    expect(container.querySelector(".hljs-literal")).toHaveTextContent("None");
  });

  it("copies text", async () => {
    const user = userEvent.setup();
    render(<CopyButton text="pip install x" />);
    await user.click(screen.getByRole("button"));
    expect(await navigator.clipboard.readText()).toBe("pip install x");
    expect(screen.getByText("Copied")).toBeInTheDocument();
  });

  it("tidies tags", () => {
    expect(addTags(["Api"], "api, db , ")).toEqual(["Api", "db"]);
  });

  it("adds a tag on Enter", async () => {
    const onChange = vi.fn();
    render(<TagInput tags={[]} draft="db" suggestions={[]} onChange={onChange} />);
    await userEvent.type(screen.getByRole("combobox"), "{Enter}");
    expect(onChange).toHaveBeenCalledWith(["db"], "");
  });

  it("shows links by site name, opening safely", () => {
    render(<Notes bug={{ notes: "careful", links: ["https://docs.python.org/3/"] }} />);
    const link = screen.getByRole("link", { name: "docs.python.org" });
    expect(link).toHaveAttribute("rel", "noopener noreferrer");
  });

  it("toggles a favourite", async () => {
    const calls = fakeServer({ "PUT /api/bugs/1/favourite": { ...BUG, favourite: true } });
    const onChange = vi.fn();
    render(<FavouriteButton bug={BUG} onChange={onChange} onError={() => {}} />);
    await userEvent.click(screen.getByRole("button", { name: "Favourite" }));
    await waitFor(() => expect(onChange).toHaveBeenCalled());
    expect(calls[0].body).toEqual({ favourite: true });
  });

  it("shows a setting's save error", async () => {
    const onSave = vi.fn(async () => { throw new Error("Current password is wrong."); });
    render(
      <SettingRow label="Email" value="a@b.com" action="Change" save="Save email" open onSave={onSave}
        fields={[{ name: "email", label: "New email", initial: "a@b.com" }]} />,
    );
    await userEvent.click(screen.getByRole("button", { name: "Save email" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Current password is wrong.");
  });
});
