import React from "react";
import { ArrowRight, Database, Lock, ServerCrash, ShieldCheck } from "lucide-react";
import { cn } from "@/lib/cn";
import { Badge } from "@/components/ui/Badge";

export const SafetyGateBanner: React.FC<{ isApprover: boolean; role?: string }> = ({
  isApprover,
  role,
}) => {
  const layers = [
    {
      index: "01",
      title: "UI Role Gate",
      detail: isApprover
        ? "Approve/reject controls enabled"
        : "Decision buttons hidden",
      icon: isApprover ? ShieldCheck : Lock,
    },
    {
      index: "02",
      title: "FastAPI RBAC",
      detail: "Non-approvers blocked (HTTP 403)",
      icon: ServerCrash,
    },
    {
      index: "03",
      title: "PostgreSQL CHECK",
      detail: "Atomic audit_log on every transition",
      icon: Database,
    },
  ];

  return (
    <div
      className={cn(
        "rounded-xl border p-4",
        isApprover
          ? "border-clinical/20 bg-clinical-soft/65"
          : "border-rule bg-well/70"
      )}
    >
      <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
        <p className="eyebrow text-[10px] text-ink-2">
          Three-Layer Human Approval Gate
        </p>
        <Badge variant={isApprover ? "clinical" : "neutral"} className="uppercase">
          {isApprover ? "approver authorized" : `role: ${role ?? "standard"} (read-only)`}
        </Badge>
      </div>

      <div className="grid grid-cols-1 gap-2.5 md:grid-cols-3">
        {layers.map(({ index, title, detail, icon: Icon }, idx) => (
          <div key={index} className="flex items-center gap-2">
            <div className="flex flex-1 items-start gap-2.5 rounded-lg border border-rule-soft bg-surface p-3">
              <div
                className={cn(
                  "mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-md border",
                  isApprover
                    ? "border-clinical/20 bg-clinical-soft text-clinical"
                    : "border-rule bg-well text-ink-2"
                )}
              >
                <Icon className="h-3.5 w-3.5" />
              </div>
              <div className="min-w-0">
                <p className="text-xs font-semibold text-ink">
                  <span className="font-data mr-1 text-[10px] text-ink-3">{index}</span>
                  {title}
                </p>
                <p className="mt-0.5 text-[11px] text-ink-2">{detail}</p>
              </div>
            </div>
            {idx < layers.length - 1 && (
              <ArrowRight className="hidden h-3.5 w-3.5 shrink-0 text-ink-3 md:block" />
            )}
          </div>
        ))}
      </div>
    </div>
  );
};
