import { useEffect, useState } from "react";

/** Crisp, calm clinical easing curve — settles cleanly without bounce. */
export const EASE_CLINICAL = [0.22, 1, 0.36, 1] as const;

/** Quick clean dismissal curve. */
export const EASE_EXIT = [0.4, 0, 1, 1] as const;

/** Shared damped spring strictly for layoutId active indicators. */
export const SPRING_INDICATOR = {
  type: "spring" as const,
  stiffness: 420,
  damping: 36,
  mass: 0.8,
};

/** Duration standards (seconds for Framer Motion). */
export const DURATION = {
  micro: 0.14,
  control: 0.2,
  page: 0.22,
  overlay: 0.26,
  sweep: 0.5,
} as const;

/** Reactive hook matching prefers-reduced-motion for Anime.js and canvas guards. */
export function usePrefersReducedMotion(): boolean {
  const [reduced, setReduced] = useState<boolean>(() => {
    if (typeof window === "undefined" || !window.matchMedia) return false;
    return window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  });

  useEffect(() => {
    if (typeof window === "undefined" || !window.matchMedia) return;
    const mq = window.matchMedia("(prefers-reduced-motion: reduce)");
    const onChange = (e: MediaQueryListEvent) => setReduced(e.matches);
    setReduced(mq.matches);
    mq.addEventListener("change", onChange);
    return () => mq.removeEventListener("change", onChange);
  }, []);

  return reduced;
}
