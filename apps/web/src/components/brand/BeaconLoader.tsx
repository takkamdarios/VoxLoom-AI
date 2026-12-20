import clsx from "clsx";
import { BEACON_GEOMETRY } from "./SignalBeaconLogo";

export interface BeaconLoaderProps {
  size?: number;
  label?: string;
  /** Centre in the viewport (full-page loads). */
  fullscreen?: boolean;
  className?: string;
}

/** Minimal pulse loader: diamond breathes, arcs echo. CSS-only; neutralised by prefers-reduced-motion. */
export function BeaconLoader({ size = 40, label = "Loading", fullscreen = false, className }: BeaconLoaderProps) {
  const arcs = [
    { d: BEACON_GEOMETRY.arcs.leftInner, delay: "0s" },
    { d: BEACON_GEOMETRY.arcs.rightInner, delay: "0s" },
    { d: BEACON_GEOMETRY.arcs.leftOuter, delay: "0.25s" },
    { d: BEACON_GEOMETRY.arcs.rightOuter, delay: "0.25s" },
  ];
  return (
    <div
      role="status"
      aria-live="polite"
      className={clsx(
        "flex flex-col items-center justify-center gap-3",
        fullscreen && "min-h-[60vh] w-full",
        className,
      )}
    >
      <svg viewBox={BEACON_GEOMETRY.viewBox} width={size} height={(size * 160) / 200} aria-hidden="true">
        {arcs.map((a, i) => (
          <path
            key={i}
            d={a.d}
            fill="none"
            stroke="#00D9DA"
            strokeWidth={BEACON_GEOMETRY.strokeWidth}
            strokeLinecap="round"
            className="animate-beacon-arc"
            style={{ animationDelay: a.delay }}
          />
        ))}
        <path
          d={BEACON_GEOMETRY.diamond}
          fill="#10E59A"
          className="animate-beacon-pulse"
          style={{ transformBox: "fill-box", transformOrigin: "center" }}
        />
      </svg>
      <span className="text-xs font-medium tracking-wide text-muted">{label}…</span>
    </div>
  );
}
