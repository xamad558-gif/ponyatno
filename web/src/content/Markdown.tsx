import type { ReactNode } from "react";

// markdown_basic (contract): paragraphs, "- " lists, **bold**, *italic*, `code`.
// Built as React nodes, never as HTML, so a rule text cannot inject markup.

// Inside Arabic text a transcription like [ɨ] would have its brackets turned
// around, and a run of Russian words would be reordered. Each is isolated
// as left-to-right; in English or French text this changes nothing.
const LTR_RUN = /(\[[^\]\n]{1,16}\]|[А-Яа-яЁё́]+(?:[‑-][А-Яа-яЁё́]+)*(?:[ ,]+[А-Яа-яЁё́]+(?:[‑-][А-Яа-яЁё́]+)*)*[.?!]?)/g;

function isolate(text: string, key: string): ReactNode[] {
  const parts: ReactNode[] = [];
  let last = 0;
  for (const match of text.matchAll(LTR_RUN)) {
    if (match.index! > last) parts.push(text.slice(last, match.index));
    const run = match[0];
    parts.push(run.startsWith("[")
      ? <bdi key={`${key}-${match.index}`} dir="ltr" className="ipa">{run}</bdi>
      : <bdi key={`${key}-${match.index}`} dir="ltr" lang="ru">{run}</bdi>);
    last = match.index! + run.length;
  }
  if (last < text.length) parts.push(text.slice(last));
  return parts;
}

function inline(text: string): ReactNode[] {
  const parts: ReactNode[] = [];
  const pattern = /(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)/g;
  let last = 0;
  for (const match of text.matchAll(pattern)) {
    if (match.index! > last) parts.push(...isolate(text.slice(last, match.index), `t${last}`));
    const token = match[0];
    const key = `${match.index}`;
    if (token.startsWith("**")) parts.push(<strong key={key}>{isolate(token.slice(2, -2), key)}</strong>);
    else if (token.startsWith("`")) parts.push(<code key={key}>{token.slice(1, -1)}</code>);
    else parts.push(<em key={key}>{isolate(token.slice(1, -1), key)}</em>);
    last = match.index! + token.length;
  }
  if (last < text.length) parts.push(...isolate(text.slice(last), `t${last}`));
  return parts;
}

export function Markdown({ text }: { text: string }) {
  const blocks = text.split(/\n\s*\n/);
  return (
    <div className="md">
      {blocks.map((block, i) => {
        const lines = block.split("\n");
        const listStart = lines.findIndex((l) => /^\s*-\s+/.test(l));
        if (listStart === -1) return <p key={i}>{inline(block.replace(/\n/g, " "))}</p>;
        return (
          <div key={i}>
            {listStart > 0 && <p>{inline(lines.slice(0, listStart).join(" "))}</p>}
            <ul>
              {lines.slice(listStart).filter((l) => /^\s*-\s+/.test(l)).map((l, j) => (
                <li key={j}>{inline(l.replace(/^\s*-\s+/, ""))}</li>
              ))}
            </ul>
          </div>
        );
      })}
    </div>
  );
}
