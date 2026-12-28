import React, { useEffect, useRef, useState } from "react";
import { animate } from "animejs";
import { cn } from "@/lib/cn";
import { usePrefersReducedMotion } from "@/lib/motion";

export interface AnimatedNumberProps {
  value: number;
  decimals?: number;
  suffix?: string;
  prefix?: string;
  duration?: number;
  className?: string;
}

/** Precision numeric ticker powered by Anime.js with tabular-nums alignment. */
export const AnimatedNumber: React.FC<AnimatedNumberProps> = ({
  value,
  decimals = 0,
  suffix = "",
  prefix = "",
  duration = 520,
  className,
}) => {
  const reduced = usePrefersReducedMotion();
  const [display, setDisplay] = useState<number>(reduced ? value : 0);
  const currentRef = useRef<{ val: number }>({ val: reduced ? value : 0 });

  useEffect(() => {
    if (reduced) {
      currentRef.current.val = value;
      setDisplay(value);
      return;
    }
    const target = currentRef.current;
    const anim = animate(target, {
      val: value,
      duration,
      ease: "outExpo",
      onUpdate: () => {
        setDisplay(target.val);
      },
    });
    return () => {
      anim.cancel();
    };
  }, [value, duration, reduced]);

  const formatted =
    decimals > 0
      ? display.toFixed(decimals)
      : Math.round(display).toLocaleString();

  return (
    <span className={cn("font-data", className)}>
      {prefix}
      {formatted}
      {suffix}
    </span>
  );
};
