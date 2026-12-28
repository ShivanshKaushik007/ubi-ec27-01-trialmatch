import React, { useEffect, useRef } from "react";
import { animate } from "animejs";
import { cn } from "@/lib/cn";
import { usePrefersReducedMotion } from "@/lib/motion";

export interface TracingBeamProps {
  children: React.ReactNode;
  className?: string;
  /** Change this key to replay the vertical clinical trace draw. */
  triggerKey?: string | number;
}

/**
 * Adapted from Aceternity UI TracingBeam: neon gradient removed and replaced
 * with a crisp hairline track + Anime.js spruce progress line for agent traces
 * and immutable referral audit trails.
 */
export const TracingBeam: React.FC<TracingBeamProps> = ({
  children,
  className,
  triggerKey,
}) => {
  const beamRef = useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();

  useEffect(() => {
    const el = beamRef.current;
    if (!el) return;
    if (reduced) {
      el.style.transform = "scaleY(1)";
      return;
    }
    el.style.transform = "scaleY(0)";
    const anim = animate(el, {
      scaleY: [0, 1],
      duration: 460,
      ease: "outExpo",
    });
    return () => {
      anim.cancel();
    };
  }, [reduced, triggerKey]);

  return (
    <div className={cn("relative pl-7", className)}>
      <div
        aria-hidden="true"
        className="absolute bottom-2 left-[10px] top-2 w-[2px] rounded-full bg-rule-soft"
      >
        <div
          ref={beamRef}
          className="h-full w-full origin-top rounded-full bg-clinical/70"
        />
      </div>
      <div className="space-y-3">{children}</div>
    </div>
  );
};
