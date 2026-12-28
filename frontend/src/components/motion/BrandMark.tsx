import React, { useEffect, useRef } from "react";
import { animate, svg } from "animejs";
import { cn } from "@/lib/cn";
import { usePrefersReducedMotion } from "@/lib/motion";

export interface BrandMarkProps {
  tone?: "default" | "forest";
  size?: "sm" | "md";
  className?: string;
}

/** Crisp precision-clinical monogram with one-shot Anime.js SVG pathway draw. */
export const BrandMark: React.FC<BrandMarkProps> = ({
  tone = "default",
  size = "md",
  className,
}) => {
  const pathRef = useRef<SVGPathElement>(null);
  const reduced = usePrefersReducedMotion();

  useEffect(() => {
    const el = pathRef.current;
    if (!el || reduced) return;
    const [drawable] = svg.createDrawable(el);
    if (!drawable) return;
    const anim = animate(drawable, {
      draw: ["0 0", "0 1"],
      duration: 540,
      ease: "outExpo",
    });
    return () => {
      anim.cancel();
    };
  }, [reduced]);

  const boxClass = size === "sm" ? "h-8 w-8 rounded-lg" : "h-9 w-9 rounded-lg";

  return (
    <div
      className={cn(
        "flex shrink-0 items-center justify-center border",
        boxClass,
        tone === "forest"
          ? "border-ink-on-forest-muted/30 bg-ink-on-forest/10 text-ink-on-forest"
          : "border-clinical bg-clinical text-surface shadow-hairline",
        className
      )}
      aria-hidden="true"
    >
      <svg
        viewBox="0 0 28 28"
        fill="none"
        className={size === "sm" ? "h-4 w-4" : "h-5 w-5"}
      >
        <path
          ref={pathRef}
          d="M3 15.5h5.2l2.3-6.5 3.4 11 2.6-7.2 1.8 2.7H25"
          stroke="currentColor"
          strokeWidth="2.1"
          strokeLinecap="round"
          strokeLinejoin="round"
        />
      </svg>
    </div>
  );
};
