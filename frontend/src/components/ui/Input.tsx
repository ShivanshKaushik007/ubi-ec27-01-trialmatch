import React from "react";
import { cn } from "@/lib/cn";

const baseFieldClass =
  "w-full rounded-lg border border-rule bg-surface px-3 text-[13px] text-ink placeholder:text-ink-3 transition-colors duration-150 hover:border-rule-strong focus:border-clinical focus:outline-none focus:ring-2 focus:ring-clinical/15 disabled:cursor-not-allowed disabled:bg-well disabled:opacity-70";

export const Input = React.forwardRef<
  HTMLInputElement,
  React.InputHTMLAttributes<HTMLInputElement>
>(({ className, ...props }, ref) => (
  <input ref={ref} className={cn(baseFieldClass, "h-9", className)} {...props} />
));
Input.displayName = "Input";

export const Select = React.forwardRef<
  HTMLSelectElement,
  React.SelectHTMLAttributes<HTMLSelectElement>
>(({ className, ...props }, ref) => (
  <select
    ref={ref}
    className={cn(baseFieldClass, "h-9 cursor-pointer pr-8", className)}
    {...props}
  />
));
Select.displayName = "Select";

export const Textarea = React.forwardRef<
  HTMLTextAreaElement,
  React.TextareaHTMLAttributes<HTMLTextAreaElement>
>(({ className, ...props }, ref) => (
  <textarea
    ref={ref}
    className={cn(baseFieldClass, "py-2 leading-relaxed", className)}
    {...props}
  />
));
Textarea.displayName = "Textarea";

export const FieldLabel: React.FC<React.LabelHTMLAttributes<HTMLLabelElement>> = ({
  className,
  ...props
}) => (
  <label
    className={cn("mb-1.5 block text-xs font-medium text-ink-2", className)}
    {...props}
  />
);
