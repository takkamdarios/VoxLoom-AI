import { Fragment } from "react";
import { tokenizeInline } from "./utils";

/**
 * Renders message text with a deliberately tiny, XSS-safe markdown subset.
 * Everything is emitted as React text nodes (never innerHTML), so HTML in the source is shown literally.
 * Only http(s) URLs become anchors.
 */
export function RichText({ text }: { text: string }) {
  const tokens = tokenizeInline(text);
  return (
    <>
      {tokens.map((tok, i) => {
        switch (tok.type) {
          case "bold":
            return (
              <strong key={i} className="font-semibold text-fg">
                {tok.value}
              </strong>
            );
          case "italic":
            return <em key={i}>{tok.value}</em>;
          case "code":
            return (
              <code key={i} className="rounded bg-surface-2 px-1 py-0.5 font-mono text-[0.85em] text-cyan">
                {tok.value}
              </code>
            );
          case "link":
            return (
              <a
                key={i}
                href={tok.href}
                target="_blank"
                rel="noopener noreferrer nofollow"
                className="break-all text-cyan underline decoration-cyan/40 underline-offset-2 hover:decoration-cyan"
              >
                {tok.value}
              </a>
            );
          case "mention":
            return (
              <span key={i} className="rounded bg-cyan/15 px-1 font-medium text-cyan">
                {tok.value}
              </span>
            );
          default:
            return <Fragment key={i}>{tok.value}</Fragment>;
        }
      })}
    </>
  );
}
