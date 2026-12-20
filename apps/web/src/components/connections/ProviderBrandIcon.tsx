import clsx from "clsx";
import { getProviderBrand, type ProviderGlyph } from "@/lib/provider-brand";

const STROKE = { fill: "none", stroke: "currentColor", strokeWidth: 1.8, strokeLinecap: "round", strokeLinejoin: "round" } as const;

/** Simple geometric glyphs on a 24×24 grid. Distinctive, not official logos. */
function Glyph({ glyph, mark }: { glyph: ProviderGlyph; mark: string }) {
  switch (glyph) {
    case "tiktok": // music note
      return (
        <g {...STROKE}>
          <path d="M14 4v10.5a3.5 3.5 0 1 1-3.5-3.5" />
          <path d="M14 4c.4 2.4 2 4 4.5 4.2" />
        </g>
      );
    case "instagram": // camera frame
      return (
        <g {...STROKE}>
          <rect x="4" y="4" width="16" height="16" rx="4.5" />
          <circle cx="12" cy="12" r="3.6" />
          <circle cx="16.8" cy="7.2" r="0.6" fill="currentColor" />
        </g>
      );
    case "youtube": // play button
      return (
        <g {...STROKE}>
          <rect x="3" y="6" width="18" height="12" rx="3.5" />
          <path d="M10.2 9.4v5.2l4.6-2.6z" fill="currentColor" />
        </g>
      );
    case "facebook": // lowercase f
      return (
        <g {...STROKE}>
          <path d="M14.5 21v-8h2.7l.5-3.2h-3.2V7.9c0-.9.5-1.6 1.7-1.6h1.6V3.5A18 18 0 0 0 15.4 3.4c-2.5 0-4.1 1.5-4.1 4.2v2.2H8.6V13h2.7v8" />
        </g>
      );
    case "openai": // interlaced hexagon rosette
      return (
        <g {...STROKE}>
          <path d="M12 3.5l6.7 3.9v7.7L12 19l-6.7-3.9V7.4z" />
          <path d="M12 3.5v7.2l6.7 3.9M12 10.7L5.3 14.6M12 19v-8.3" opacity="0.7" />
        </g>
      );
    case "chatgpt": // chat bubble with spark
      return (
        <g {...STROKE}>
          <path d="M5 5.5h14a1.5 1.5 0 0 1 1.5 1.5v8a1.5 1.5 0 0 1-1.5 1.5h-7l-4 3v-3H5A1.5 1.5 0 0 1 3.5 15V7A1.5 1.5 0 0 1 5 5.5z" />
          <path d="M12 8.2l.9 2 2 .9-2 .9-.9 2-.9-2-2-.9 2-.9z" fill="currentColor" stroke="none" />
        </g>
      );
    case "local_ai": // chip
      return (
        <g {...STROKE}>
          <rect x="6.5" y="6.5" width="11" height="11" rx="2" />
          <rect x="10" y="10" width="4" height="4" rx="0.8" />
          <path d="M9.5 3.5v3M14.5 3.5v3M9.5 17.5v3M14.5 17.5v3M3.5 9.5h3M3.5 14.5h3M17.5 9.5h3M17.5 14.5h3" />
        </g>
      );
    case "runway": // runway lines converging
      return (
        <g {...STROKE}>
          <path d="M9 20L11 4M15 20L13 4" />
          <path d="M12 8v2M12 13v2M12 18v1.5" />
        </g>
      );
    case "ffmpeg": // film strip
      return (
        <g {...STROKE}>
          <rect x="4" y="4.5" width="16" height="15" rx="2" />
          <path d="M8.5 4.5v15M15.5 4.5v15M4 9h4.5M4 15h4.5M15.5 9H20M15.5 15H20" />
        </g>
      );
    case "whatsapp": // speech bubble with handset hint
      return (
        <g {...STROKE}>
          <path d="M4 20l1.3-4.2A8 8 0 1 1 8.2 18.7z" />
          <path d="M9.3 9.2c.2 2.2 2.3 4.3 4.6 4.7l1.1-1.2-1.8-1-.7.6c-.8-.4-1.5-1.1-1.9-1.9l.6-.7-1-1.8z" fill="currentColor" stroke="none" />
        </g>
      );
    case "email": // envelope
      return (
        <g {...STROKE}>
          <rect x="3.5" y="5.5" width="17" height="13" rx="2.5" />
          <path d="M4.5 7.5l7.5 5.5 7.5-5.5" />
        </g>
      );
    case "in_app": // bell
      return (
        <g {...STROKE}>
          <path d="M6 16.5V11a6 6 0 0 1 12 0v5.5l1.5 1.5h-15z" />
          <path d="M10 20.5a2.2 2.2 0 0 0 4 0" />
        </g>
      );
    default:
      return (
        <text x="12" y="16.5" textAnchor="middle" fontSize="12" fontWeight="700" fill="currentColor" fontFamily="inherit">
          {mark}
        </text>
      );
  }
}

export interface ProviderBrandIconProps {
  providerKey: string;
  /** Display name from the API; used when the provider key is not a known brand. */
  name?: string;
  size?: number;
  className?: string;
  /** Accessible name. Defaults to "<Provider> logo". Pass `""` to mark purely decorative. */
  label?: string;
}

/** Tinted tile with a distinctive glyph per provider. Presentation only — conveys no connection state. */
export function ProviderBrandIcon({ providerKey, name, size = 40, className, label }: ProviderBrandIconProps) {
  const brand = getProviderBrand(providerKey, name);
  const accessible = label ?? `${brand.label} logo`;
  const decorative = accessible === "";
  const icon = Math.round(size * 0.6);
  return (
    <span
      data-provider={providerKey}
      data-glyph={brand.glyph}
      className={clsx("inline-flex shrink-0 items-center justify-center rounded-xl border", className)}
      style={{
        width: size,
        height: size,
        color: brand.color,
        borderColor: `color-mix(in srgb, ${brand.color} 35%, transparent)`,
        backgroundColor: `color-mix(in srgb, ${brand.color} 12%, transparent)`,
      }}
    >
      <svg
        viewBox="0 0 24 24"
        width={icon}
        height={icon}
        role={decorative ? undefined : "img"}
        aria-label={decorative ? undefined : accessible}
        aria-hidden={decorative ? true : undefined}
        focusable="false"
      >
        <Glyph glyph={brand.glyph} mark={brand.mark} />
      </svg>
    </span>
  );
}
