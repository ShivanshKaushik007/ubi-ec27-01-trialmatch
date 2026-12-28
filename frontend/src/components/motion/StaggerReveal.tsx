import React, { useEffect, useRef } from "react";
import { animate, stagger } from "animejs";
import { cn } from "@/lib/cn";
import { usePrefersReducedMotion } from "@/lib/motion";

export interface StaggerRevealProps {
  children: React.ReactNode;
  className?: string;
  /** Change this key to re-trigger stagger after filter/page changes. */
  triggerKey?: string | number;
  selector?: string;
  stepMs?: number;
  maxAnimated?: number;
}

/**
 * Lightweight Anime.js staggered entrance container.
 * Caps animated items so dense clinical lists stay snappy.
 */
export const StaggerReveal: React.FC<StaggerRevealProps> = ({
  children,
  className,
  triggerKey,
  selector = "[data-stagger-item]",
  stepMs = 28,
  maxAnimated = 14,
}) => {
  const containerRef = useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();

  useEffect(() => {
    const root = containerRef.current;
    if (!root || reduced) return;
    const nodes = Array.from(root.querySelectorAll<HTMLElement>(selector)).slice(
      0,
      maxAnimated
    );
    if (nodes.length === 0) return;

    const anim = animate(nodes, {
      opacity: [0, 1],
      translateY: [6, 0],
      duration: 320,
      delay: stagger(stepMs),
      ease: "outExpo",
    });

    return () => {
      anim.cancel();
    };
  }, [triggerKey, selector, stepMs, maxAnimated, reduced]);

  return (
    <div ref={containerRef} className={cn(className)}>
      {children}
    </div>
  );
};
