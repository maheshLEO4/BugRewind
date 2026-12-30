import hljs from "highlight.js/lib/core";
import bash from "highlight.js/lib/languages/bash";
import c from "highlight.js/lib/languages/c";
import cpp from "highlight.js/lib/languages/cpp";
import csharp from "highlight.js/lib/languages/csharp";
import css from "highlight.js/lib/languages/css";
import go from "highlight.js/lib/languages/go";
import java from "highlight.js/lib/languages/java";
import javascript from "highlight.js/lib/languages/javascript";
import json from "highlight.js/lib/languages/json";
import php from "highlight.js/lib/languages/php";
import python from "highlight.js/lib/languages/python";
import rust from "highlight.js/lib/languages/rust";
import sql from "highlight.js/lib/languages/sql";
import typescript from "highlight.js/lib/languages/typescript";
import xml from "highlight.js/lib/languages/xml";
import CopyButton from "./CopyButton.jsx";

Object.entries({ bash, c, cpp, csharp, css, go, java, javascript, json, php, python, rust, sql, typescript, xml })
  .forEach(([name, grammar]) => hljs.registerLanguage(name, grammar));

const ALIASES = { "c++": "cpp", "c#": "csharp", mysql: "sql", git: "bash", shell: "bash", react: "javascript" };

function grammarFor(language) {
  const name = language.trim().toLowerCase();
  const resolved = ALIASES[name] || name;
  return hljs.getLanguage(resolved) ? resolved : null;
}

// Prose stays plain. Text counts as code when at least half of its lines look like code.
function looksLikeCode(text) {
  const lines = text.split("\n").filter((line) => line.trim());
  const code = lines.filter((line) =>
    /[{};]\s*$|^\s{2,}\S|=>|^\s*(def|class|import|from|const|let|var|function|return|if|for|SELECT|INSERT|UPDATE|ALTER|CREATE|SHOW|git|npm|uv|pip)\b|^\s*[\w.\[\]]+\s*(=|\()/.test(line));
  return lines.length > 0 && code.length * 2 >= lines.length;
}

function Block({ text, grammar }) {
  // highlight() escapes the input, so this HTML contains only its own <span> tags.
  const html = grammar && hljs.highlight(text, { language: grammar, ignoreIllegals: true }).value;
  return (
    <div className="block-code">
      <CopyButton text={text} label={grammar ? "Copy code" : "Copy"} />
      <pre>{html ? <code dangerouslySetInnerHTML={{ __html: html }} /> : text}</pre>
    </div>
  );
}

export default function Code({ text, language }) {
  // Parts between ``` fences are always code.
  const parts = text.split(/^```([\w+#-]*)[ \t]*\n([\s\S]*?)\n```[ \t]*$/m);
  if (parts.length === 1) {
    return (
      <div className="fix">
        <Block text={text} grammar={looksLikeCode(text) ? grammarFor(language) : null} />
      </div>
    );
  }
  const blocks = [];
  for (let i = 0; i < parts.length; i += 3) {
    const prose = parts[i].trim();
    if (prose) blocks.push(<pre key={i}>{prose}</pre>);
    if (i + 2 < parts.length) {
      blocks.push(<Block key={i + 1} text={parts[i + 2]} grammar={grammarFor(parts[i + 1] || language)} />);
    }
  }
  return <div className="fix">{blocks}</div>;
}
