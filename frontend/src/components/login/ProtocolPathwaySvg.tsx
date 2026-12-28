import React, { useEffect, useRef } from "react";
import { animate, stagger, svg } from "animejs";
import { Database, MessageSquareQuote, ShieldCheck } from "lucide-react";
import { usePrefersReducedMotion } from "@/lib/motion";

const steps = [
  {
    key: "ingest",
    index: "01",
    label: "Ingest & DQ",
    detail: "Bronze → Silver → Gold",
    icon: Database,
  },
  {
    key: "rag",
    index: "02",
    label: "Cited RAG & Agent",
    detail: "Hybrid rule + LLM trace",
    icon: MessageSquareQuote,
  },
  {
    key: "gate",
    index: "03",
    label: "Approver Gate",
    detail: "RBAC + atomic audit log",
    icon: ShieldCheck,
  },
];

/** Editorial horizontal workflow diagram drawn cleanly on mount via Anime.js. */
export const ProtocolPathwaySvg: React.FC = () => {
  const lineRef = useRef<SVGLineElement>(null);
  const gridRef = useRef<HTMLDivElement>(null);
  const reduced = usePrefersReducedMotion();

  useEffect(() => {
    if (reduced) return;
    const cleanups: Array<() => void> = [];

    if (lineRef.current) {
      const [drawable] = svg.createDrawable(lineRef.current);
      if (drawable) {
        const lineAnim = animate(drawable, {
          draw: ["0 0", "0 1"],
          duration: 620,
          ease: "outExpo",
        });
        cleanups.push(() => lineAnim.cancel());
      }
    }

    if (gridRef.current) {
      const nodes = gridRef.current.querySelectorAll<HTMLElement>("[data-pathway-node]");
      const nodeAnim = animate(nodes, {
        opacity: [0, 1],
        translateY: [6, 0],
        duration: 380,
        delay: stagger(110, { start: 80 }),
        ease: "outExpo",
      });
      cleanups.push(() => nodeAnim.cancel());
    }

    return () => cleanups.forEach((fn) => fn());
  }, [reduced]);

  return (
    <div className="relative">
      <svg
        aria-hidden="true"
        className="pointer-events-none hidden h-4 w-full sm:block"
        viewBox="0 0 600 16"
        preserveAspectRatio="none"
      >
        <line
          x1="12"
          y1="8"
          x2="588"
          y2="8"
          stroke="rgba(201, 216, 212, 0.22)"
          strokeWidth="1.5"
        />
        <line
          ref={lineRef}
          x1="12"
          y1="8"
          x2="588"
          y2="8"
          stroke="#c9d8d4"
          strokeWidth="1.5"
          strokeLinecap="round"
        />
      </svg>

      <div ref={gridRef} className="mt-2 grid grid-cols-1 gap-3 sm:grid-cols-3">
        {steps.map(({ key, index, label, detail, icon: Icon }) => (
          <div
            key={key}
            data-pathway-node
            className="rounded-xl border border-ink-on-forest-muted/20 bg-ink-on-forest/[0.06] p-3.5"
          >
            <div className="flex items-center justify-between text-ink-on-forest-muted">
              <span className="font-data text-[10px] tracking-wider">{index}</span>
              <Icon className="h-3.5 w-3.5" />
            </div>
            <p className="mt-2 text-[13px] font-semibold text-ink-on-forest">
              {label}
            </p>
            <p className="mt-0.5 text-[11px] text-ink-on-forest-muted">
              {detail}
            </p>
          </div>
        ))}
      </div>
    </div>
  );
};
