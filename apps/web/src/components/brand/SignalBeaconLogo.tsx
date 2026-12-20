"use client";

import { motion, useReducedMotion } from "framer-motion";
import clsx from "clsx";

/**
 * Signal Beacon (logo option 05).
 * Geometry is shared with /public/brand/signal-beacon.svg — viewBox 0 0 200 160.
 *   - centre: four-point concave diamond (emerald)
 *   - echo arcs: two pairs left / right (cyan), rounded caps, open top & bottom
 */
export const BEACON_GEOMETRY = {
  viewBox: "0 0 200 160",
  diamond: "M100 52 Q106 74 128 80 Q106 86 100 108 Q94 86 72 80 Q94 74 100 52 Z",
  arcs: {
    leftInner: "M66.5 42.8 A50 50 0 0 0 66.5 117.2",
    leftOuter: "M47.8 22 A78 78 0 0 0 47.8 138",
    rightInner: "M133.5 42.8 A50 50 0 0 1 133.5 117.2",
    rightOuter: "M152.2 22 A78 78 0 0 1 152.2 138",
  },
  strokeWidth: 9,
} as const;

export type BeaconVariant = "color" | "mono-light" | "mono-dark";

const COLORS: Record<BeaconVariant, { diamond: string; arc: string }> = {
  color: { diamond: "#10E59A", arc: "#00D9DA" },
  "mono-light": { diamond: "#F8FAFC", arc: "#F8FAFC" },
  "mono-dark": { diamond: "#090E18", arc: "#090E18" },
};

export interface SignalBeaconLogoProps {
  /** Width of the icon mark in px. */
  size?: number;
  variant?: BeaconVariant;
  /** Play the splash animation (diamond fade/scale, staggered arc draw, wordmark reveal). */
  animated?: boolean;
  showWordmark?: boolean;
  /** `stacked`: wordmark under icon. `inline`: wordmark to the right. */
  layout?: "stacked" | "inline";
  className?: string;
  /** Delay (s) before the animation starts. */
  delay?: number;
  title?: string;
}

const EASE = [0.22, 1, 0.36, 1] as const;

export function SignalBeaconLogo({
  size = 48,
  variant = "color",
  animated = false,
  showWordmark = false,
  layout = "stacked",
  className,
  delay = 0,
  title = "VoxLoom AI",
}: SignalBeaconLogoProps) {
  const reduced = useReducedMotion();
  const play = animated && !reduced;
  const c = COLORS[variant];
  const height = (size * 160) / 200;

  const arcOrder: { d: string; order: number }[] = [
    { d: BEACON_GEOMETRY.arcs.leftInner, order: 0 },
    { d: BEACON_GEOMETRY.arcs.rightInner, order: 0 },
    { d: BEACON_GEOMETRY.arcs.leftOuter, order: 1 },
    { d: BEACON_GEOMETRY.arcs.rightOuter, order: 1 },
  ];

  const wordmarkSize = layout === "stacked" ? size * 0.3 : size * 0.42;
  const wordColor = variant === "mono-dark" ? "#090E18" : "#F8FAFC";
  const aiColor = variant === "color" ? "#00D9DA" : wordColor;

  return (
    <div
      className={clsx(
        "inline-flex items-center",
        layout === "stacked" ? "flex-col gap-3" : "flex-row gap-3",
        className,
      )}
      data-testid="signal-beacon-logo"
    >
      <svg
        viewBox={BEACON_GEOMETRY.viewBox}
        width={size}
        height={height}
        role="img"
        aria-label={title}
        style={{ overflow: "visible" }}
      >
        <title>{title}</title>
        {arcOrder.map((arc, i) =>
          play ? (
            <motion.path
              key={i}
              d={arc.d}
              fill="none"
              stroke={c.arc}
              strokeWidth={BEACON_GEOMETRY.strokeWidth}
              strokeLinecap="round"
              pathLength={1}
              strokeDasharray="1 1"
              initial={{ strokeDashoffset: 1, opacity: 0 }}
              animate={{ strokeDashoffset: 0, opacity: 1 }}
              transition={{
                strokeDashoffset: { duration: 0.8, ease: EASE, delay: delay + 0.55 + arc.order * 0.22 },
                opacity: { duration: 0.15, delay: delay + 0.55 + arc.order * 0.22 },
              }}
            />
          ) : (
            <path
              key={i}
              d={arc.d}
              fill="none"
              stroke={c.arc}
              strokeWidth={BEACON_GEOMETRY.strokeWidth}
              strokeLinecap="round"
            />
          ),
        )}
        {play ? (
          <motion.path
            d={BEACON_GEOMETRY.diamond}
            fill={c.diamond}
            style={{ transformBox: "fill-box", transformOrigin: "center" }}
            initial={{ opacity: 0, scale: 0.35, rotate: -20 }}
            animate={{ opacity: 1, scale: 1, rotate: 0 }}
            transition={{ duration: 0.7, ease: EASE, delay }}
          />
        ) : (
          <path d={BEACON_GEOMETRY.diamond} fill={c.diamond} />
        )}
      </svg>

      {showWordmark &&
        (play ? (
          <motion.span
            className="select-none font-bold leading-none tracking-tight"
            style={{ fontSize: wordmarkSize }}
            initial={{ opacity: 0, y: 8, clipPath: "inset(0 100% 0 0)" }}
            animate={{ opacity: 1, y: 0, clipPath: "inset(0 0% 0 0)" }}
            transition={{ duration: 0.7, ease: EASE, delay: delay + 1.15 }}
          >
            <span style={{ color: wordColor }}>VoxLoom</span>{" "}
            <span style={{ color: aiColor }}>AI</span>
          </motion.span>
        ) : (
          <span className="select-none font-bold leading-none tracking-tight" style={{ fontSize: wordmarkSize }}>
            <span style={{ color: wordColor }}>VoxLoom</span> <span style={{ color: aiColor }}>AI</span>
          </span>
        ))}
    </div>
  );
}
