import React, { useEffect, useState } from "react";
import { apiRequest } from "@/api/client";
import type { HealthStatus } from "@/types/api";
import { cn } from "@/lib/cn";

/** Live API & database status badge polling GET /health calmly every 60s. */
export const HealthIndicator: React.FC<{ collapsed?: boolean }> = ({
  collapsed = false,
}) => {
  const [health, setHealth] = useState<HealthStatus | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    let active = true;
    const check = () => {
      apiRequest<HealthStatus>("/health")
        .then((res) => {
          if (!active) return;
          setHealth(res);
          setFailed(false);
        })
        .catch(() => {
          if (!active) return;
          setFailed(true);
        });
    };
    check();
    const id = window.setInterval(check, 60_000);
    return () => {
      active = false;
      window.clearInterval(id);
    };
  }, []);

  const ok = !failed && health?.status === "ok" && health?.database === "ok";
  const pending = !failed && health === null;
  const label = pending ? "Checking API…" : ok ? "API & DB Online" : "API Degraded";

  return (
    <div
      className={cn(
        "flex items-center gap-2 rounded-lg border border-rule-soft bg-surface px-2.5 py-1.5 text-[11px] text-ink-2",
        collapsed && "justify-center px-0"
      )}
      title={
        health
          ? `${health.app_name} (${health.environment}) · DB: ${health.database}`
          : label
      }
    >
      <span
        className={cn(
          "h-1.5 w-1.5 shrink-0 rounded-full",
          pending
            ? "bg-rule-strong"
            : ok
            ? "animate-health-pulse bg-positive"
            : "bg-caution"
        )}
      />
      {!collapsed && <span className="font-data truncate">{label}</span>}
    </div>
  );
};
