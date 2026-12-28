import React, { useEffect, useRef } from "react";
import { animate } from "animejs";
import { cn } from "@/lib/cn";
import { usePrefersReducedMotion } from "@/lib/motion";

export interface FitScoreRingProps {
  score: number;
  size?: number;
  strokeWidth?: number;
  label?: string;
  className?: string;
}

/**
 * Radial SVG fit-score gauge animated via Anime.js strokeDashoffset.
 * Uses only clinical accent / neutral status tones (no traffic-light glare).
 */
export const FitScoreRing: React.FC<FitScoreRingProps> = ({
  score,
  size = 64,
  strokeWidth = 5,
  label,
  className,
}) => {
  const clamped = Math.max(0, Math.min(100, score));
  const radius = (size - strokeWidth) / 2;
  const circumference = 2 * Math.PI * radius;
  const targetOffset = circumference * (1 - clamped / 100);
  const circleRef = useRef<SVGCircleElement>(null);
  const reduced = usePrefersReducedMotion();

  useEffect(() => {
    const el = circleRef.current;
    if (!el) return;
    if (reduced) {
      el.style.strokeDashoffset = String(targetOffset);
      return;
    }
    el.style.strokeDashoffset = String(circumference);
    const anim = animate(el, {
      strokeDashoffset: [circumference, targetOffset],
      duration: 540,
      ease: "outExpo",
    });
    return () => {
      anim.cancel();
    };
  }, [circumference, targetOffset, reduced]);

  const strokeColor =
    clamped >= 75
      ? "var(--accent)"
      : clamped >= 50
      ? "var(--status-info)"
      : "var(--status-warn)";

  return (
    <div
      className={cn("relative inline-flex shrink-0 items-center justify-center", className)}
      style={{ width: size, height: size }}
      aria-label={label ?? `Fit score ${Math.round(clamped)} out of 100`}
    >
      <svg width={size} height={size} className="-rotate-90">
        <circle
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke="var(--border-subtle)"
          strokeWidth={strokeWidth}
        />
        <circle
          ref={circleRef}
          cx={size / 2}
          cy={size / 2}
          r={radius}
          fill="none"
          stroke={strokeColor}
          strokeWidth={strokeWidth}
          strokeLinecap="round"
          strokeDasharray={circumference}
          strokeDashoffset={targetOffset}
        />
      </svg>
      <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center">
        <span className="font-data text-sm font-semibold leading-none text-ink">
          {Math.round(clamped)}
        </span>
      </div>
    </div>
  );
};
