/** Parse a comma- or newline-separated list into trimmed, de-duplicated, non-empty items. */
export function parseList(input: string): string[] {
  const seen = new Set<string>();
  const out: string[] = [];
  for (const raw of input.split(/[\n,]/)) {
    const v = raw.trim();
    const k = v.toLowerCase();
    if (v && !seen.has(k)) {
      seen.add(k);
      out.push(v);
    }
  }
  return out;
}

export function formatList(items: string[] | null | undefined): string {
  return (items ?? []).join(", ");
}

/** Parse lines of `from => to` (also accepts `->` or `:`) into a replacement map. */
export function parseReplacements(input: string): { map: Record<string, string>; invalid: string[] } {
  const map: Record<string, string> = {};
  const invalid: string[] = [];
  for (const line of input.split("\n")) {
    const trimmed = line.trim();
    if (!trimmed) continue;
    const m = trimmed.match(/^(.+?)\s*(?:=>|->|:)\s*(.+)$/);
    if (!m) {
      invalid.push(trimmed);
      continue;
    }
    map[m[1].trim()] = m[2].trim();
  }
  return { map, invalid };
}

export function formatReplacements(map: Record<string, string> | null | undefined): string {
  return Object.entries(map ?? {})
    .map(([k, v]) => `${k} => ${v}`)
    .join("\n");
}
