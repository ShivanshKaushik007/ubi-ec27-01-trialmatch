import React from "react";
import { AlertCircle, Inbox, Loader2 } from "lucide-react";

export const LoadingState: React.FC<{ label?: string }> = ({ label = "Loading data..." }) => (
  <div className="flex flex-col items-center justify-center rounded-xl border border-slate-200 bg-white py-12 text-slate-500">
    <Loader2 className="mb-2 h-6 w-6 animate-spin text-teal-600" />
    <p className="text-sm">{label}</p>
  </div>
);

export const EmptyState: React.FC<{ title: string; subtitle?: string }> = ({ title, subtitle }) => (
  <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white py-12 text-center">
    <Inbox className="mb-2 h-7 w-7 text-slate-400" />
    <p className="font-medium text-slate-700">{title}</p>
    {subtitle && <p className="mt-1 max-w-md text-sm text-slate-500">{subtitle}</p>}
  </div>
);

export const ErrorState: React.FC<{ message: string; onRetry?: () => void }> = ({
  message,
  onRetry,
}) => (
  <div className="flex items-start justify-between gap-4 rounded-xl border border-rose-200 bg-rose-50 p-4 text-rose-800">
    <div className="flex items-start gap-2">
      <AlertCircle className="mt-0.5 h-5 w-5 shrink-0" />
      <p className="text-sm">{message}</p>
    </div>
    {onRetry && (
      <button
        onClick={onRetry}
        className="shrink-0 rounded-lg border border-rose-300 bg-white px-3 py-1 text-xs font-medium text-rose-700 hover:bg-rose-100"
      >
        Retry
      </button>
    )}
  </div>
);
