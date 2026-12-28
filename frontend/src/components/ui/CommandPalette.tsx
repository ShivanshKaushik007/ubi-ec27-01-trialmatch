import React, { useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import * as Dialog from "@radix-ui/react-dialog";
import { Command } from "cmdk";
import {
  Activity,
  ArrowRight,
  ClipboardList,
  MessageSquareText,
  Search,
  Users,
} from "lucide-react";
import { apiRequest, buildQuery } from "@/api/client";
import type { Patient } from "@/types/api";

const routeCommands = [
  { to: "/", label: "Dashboard & Data Quality", hint: "Gold KPIs & DQ checks", icon: Activity },
  { to: "/patients", label: "Synthetic Patients", hint: "Manage de-identified profiles", icon: Users },
  { to: "/trials", label: "Trial Match", hint: "Ranked non-demographic fit search", icon: Search },
  { to: "/eligibility", label: "Eligibility & Cited RAG", hint: "Agent run & grounded Q&A", icon: MessageSquareText },
  { to: "/referrals", label: "Referral Queue", hint: "Human approval gate & audit", icon: ClipboardList },
];

export interface CommandPaletteProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
}

/**
 * 21st.dev-style Ctrl+K Command Palette built on cmdk + Radix Dialog.
 * Lets coordinators jump across routes, search synthetic patients, or open any NCT ID.
 */
export const CommandPalette: React.FC<CommandPaletteProps> = ({
  open,
  onOpenChange,
}) => {
  const navigate = useNavigate();
  const [query, setQuery] = useState("");
  const [patients, setPatients] = useState<Patient[]>([]);

  useEffect(() => {
    const onKeyDown = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        onOpenChange(!open);
      }
    };
    window.addEventListener("keydown", onKeyDown);
    return () => window.removeEventListener("keydown", onKeyDown);
  }, [open, onOpenChange]);

  useEffect(() => {
    if (!open) {
      setQuery("");
      return;
    }
    const clean = query.trim();
    const timer = window.setTimeout(() => {
      const qs = buildQuery({ search: clean || undefined, page: 1, page_size: 5 });
      apiRequest<{ items: Patient[] }>(`/patients${qs}`)
        .then((res) => setPatients(res.items))
        .catch(() => setPatients([]));
    }, 180);
    return () => window.clearTimeout(timer);
  }, [query, open]);

  const trimmed = query.trim().toUpperCase();
  const isNct = /^NCT\d{8}$/.test(trimmed);

  const go = (path: string) => {
    onOpenChange(false);
    navigate(path);
  };

  return (
    <Dialog.Root open={open} onOpenChange={onOpenChange}>
      <Dialog.Portal>
        <Dialog.Overlay className="fixed inset-0 z-50 bg-ink/25 backdrop-blur-[2px]" />
        <Dialog.Content
          aria-label="Quick command menu"
          className="fixed left-1/2 top-[16%] z-50 w-[calc(100%-2rem)] max-w-lg -translate-x-1/2 overflow-hidden rounded-2xl border border-rule bg-surface shadow-overlay focus:outline-none"
        >
          <Command
            label="Quick jump"
            shouldFilter={false}
            className="flex flex-col"
          >
            <div className="flex items-center gap-2.5 border-b border-rule-soft px-4 py-3">
              <Search className="h-4 w-4 shrink-0 text-ink-3" />
              <Command.Input
                value={query}
                onValueChange={setQuery}
                placeholder="Jump to page, patient name, or NCT ID (e.g. NCT90000001)…"
                className="w-full bg-transparent text-[13px] text-ink placeholder:text-ink-3 focus:outline-none"
              />
              <kbd className="font-data hidden rounded-md border border-rule bg-well px-1.5 py-0.5 text-[10px] text-ink-3 sm:inline-block">
                ESC
              </kbd>
            </div>

            <Command.List className="max-h-80 overflow-y-auto p-2">
              {isNct && (
                <Command.Group
                  heading="Direct Study Lookup"
                  className="[&_[cmdk-group-heading]]:eyebrow [&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-ink-3"
                >
                  <Command.Item
                    value={`nct-${trimmed}`}
                    onSelect={() => go(`/eligibility?nct_id=${trimmed}`)}
                    className="flex cursor-pointer items-center justify-between rounded-lg px-2.5 py-2 text-[13px] text-ink data-[selected=true]:bg-clinical-soft data-[selected=true]:text-clinical"
                  >
                    <span className="flex items-center gap-2">
                      <span className="font-data rounded-md bg-ink px-1.5 py-0.5 text-[11px] text-surface">
                        {trimmed}
                      </span>
                      <span>Open in Eligibility &amp; RAG</span>
                    </span>
                    <ArrowRight className="h-3.5 w-3.5" />
                  </Command.Item>
                </Command.Group>
              )}

              <Command.Group
                heading="Navigation"
                className="[&_[cmdk-group-heading]]:eyebrow [&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-ink-3"
              >
                {routeCommands
                  .filter((r) => {
                    if (!query.trim()) return true;
                    const q = query.toLowerCase();
                    return (
                      r.label.toLowerCase().includes(q) ||
                      r.hint.toLowerCase().includes(q)
                    );
                  })
                  .map(({ to, label, hint, icon: Icon }) => (
                    <Command.Item
                      key={to}
                      value={label}
                      onSelect={() => go(to)}
                      className="flex cursor-pointer items-center justify-between rounded-lg px-2.5 py-2 text-[13px] text-ink data-[selected=true]:bg-well"
                    >
                      <span className="flex items-center gap-2.5">
                        <Icon className="h-4 w-4 text-ink-3" />
                        <span>
                          <span className="font-medium">{label}</span>
                          <span className="ml-2 hidden text-xs text-ink-3 sm:inline">
                            {hint}
                          </span>
                        </span>
                      </span>
                      <ArrowRight className="h-3.5 w-3.5 text-ink-3" />
                    </Command.Item>
                  ))}
              </Command.Group>

              {patients.length > 0 && (
                <Command.Group
                  heading="Synthetic Patients"
                  className="mt-1 border-t border-rule-soft pt-1 [&_[cmdk-group-heading]]:eyebrow [&_[cmdk-group-heading]]:px-2 [&_[cmdk-group-heading]]:py-1.5 [&_[cmdk-group-heading]]:text-ink-3"
                >
                  {patients.map((p) => (
                    <Command.Item
                      key={p.id}
                      value={`patient-${p.id}`}
                      onSelect={() => go(`/trials?patient_id=${p.id}`)}
                      className="flex cursor-pointer items-center justify-between rounded-lg px-2.5 py-2 text-[13px] text-ink data-[selected=true]:bg-well"
                    >
                      <span className="min-w-0 truncate">
                        <span className="font-medium">{p.display_name}</span>
                        <span className="font-data ml-2 text-[11px] text-ink-3">
                          {p.external_code} · {p.age}y {p.sex}
                        </span>
                      </span>
                      <span className="text-[11px] font-medium text-clinical">
                        Match
                      </span>
                    </Command.Item>
                  ))}
                </Command.Group>
              )}

              {!isNct && patients.length === 0 && query.trim() && (
                <div className="px-3 py-6 text-center text-xs text-ink-3">
                  No matching pages or patients. Enter a full 8-digit{" "}
                  <span className="font-data">NCT00000000</span> ID to jump directly to a trial.
                </div>
              )}
            </Command.List>
          </Command>
        </Dialog.Content>
      </Dialog.Portal>
    </Dialog.Root>
  );
};
