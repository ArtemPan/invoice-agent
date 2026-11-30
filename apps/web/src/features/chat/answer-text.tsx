type Block = { kind: "paragraph"; lines: string[] } | { kind: "list"; items: string[] };

const ITEM = /^\s*[-*•–—]\s+/;
const BARE_MARKER = /^\s*[-*•–—]\s*$/;

export function blocksOf(text: string): Block[] {
  const blocks: Block[] = [];
  for (const line of text.split("\n")) {
    const last = blocks.at(-1);
    if (BARE_MARKER.test(line)) {
      continue;
    }
    if (!line.trim()) {
      blocks.push({ kind: "paragraph", lines: [] });
    } else if (ITEM.test(line)) {
      const item = line.replace(ITEM, "");
      if (last?.kind === "list") {
        last.items.push(item);
      } else {
        blocks.push({ kind: "list", items: [item] });
      }
    } else if (last?.kind === "paragraph") {
      last.lines.push(line);
    } else {
      blocks.push({ kind: "paragraph", lines: [line] });
    }
  }
  return blocks.filter((block) => (block.kind === "list" ? block.items.length > 0 : block.lines.length > 0));
}

export function AnswerText({ text }: { text: string }) {
  return (
    <div className="flex flex-col gap-2">
      {blocksOf(text).map((block, index) =>
        block.kind === "list" ? (
          <ul key={index} className="flex list-disc flex-col gap-1 pl-5 marker:text-muted">
            {block.items.map((item, position) => (
              <li key={position}>{item}</li>
            ))}
          </ul>
        ) : (
          <p key={index} className="whitespace-pre-wrap">
            {block.lines.join("\n")}
          </p>
        ),
      )}
    </div>
  );
}
