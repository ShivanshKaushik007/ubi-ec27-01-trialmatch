import React from "react";
import { CheckSquare, ShieldCheck } from "lucide-react";

/** Clean role-capability reference without exposing credentials in client code. */
export const RoleMatrixCard: React.FC = () => (
  <div className="rounded-xl border border-rule-soft bg-well/65 p-4">
    <p className="eyebrow text-[10px] text-ink-3">Role-Based Access Control</p>
    <div className="mt-3 grid grid-cols-1 gap-2.5 sm:grid-cols-2">
      <div className="rounded-lg border border-rule-soft bg-surface p-3">
        <div className="flex items-center gap-1.5 text-ink-2">
          <CheckSquare className="h-3.5 w-3.5" />
          <span className="font-data text-[11px] font-semibold uppercase">standard</span>
        </div>
        <p className="mt-1.5 text-[12px] leading-snug text-ink-2">
          Manage synthetic patients, search trials, run the agent, and draft referrals.
        </p>
      </div>
      <div className="rounded-lg border border-clinical/20 bg-clinical-soft/70 p-3">
        <div className="flex items-center gap-1.5 text-clinical">
          <ShieldCheck className="h-3.5 w-3.5" />
          <span className="font-data text-[11px] font-semibold uppercase">approver</span>
        </div>
        <p className="mt-1.5 text-[12px] leading-snug text-ink">
          Approve or reject pending referrals with atomic audit-log enforcement.
        </p>
      </div>
    </div>
    <p className="mt-2.5 text-[11px] leading-relaxed text-ink-3">
      Demo account credentials are loaded securely from your local environment configuration (<span className="font-data">.env</span>).
    </p>
  </div>
);
