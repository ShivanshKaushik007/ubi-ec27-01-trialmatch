import React, { useState } from "react";
import { Plus, X } from "lucide-react";

export interface TagInputProps {
  values: string[];
  onChange: (next: string[]) => void;
  placeholder?: string;
  suggestions?: string[];
  ariaLabel?: string;
}

/** Accessible chip-based input for diagnoses and current medications. */
export const TagInput: React.FC<TagInputProps> = ({
  values,
  onChange,
  placeholder = "Type and press Enter…",
  suggestions = [],
  ariaLabel,
}) => {
  const [draft, setDraft] = useState("");

  const addTag = (raw: string) => {
    const clean = raw.trim();
    if (!clean) return;
    if (values.some((v) => v.toLowerCase() === clean.toLowerCase())) {
      setDraft("");
      return;
    }
    onChange([...values, clean]);
    setDraft("");
  };

  const removeTag = (target: string) => {
    onChange(values.filter((v) => v !== target));
  };

  const remainingSuggestions = suggestions.filter(
    (s) => !values.some((v) => v.toLowerCase() === s.toLowerCase())
  );

  return (
    <div className="space-y-2">
      <div className="flex flex-wrap items-center gap-1.5 rounded-lg border border-rule bg-surface px-2.5 py-2 focus-within:border-clinical focus-within:ring-2 focus-within:ring-clinical/15">
        {values.map((tag) => (
          <span
            key={tag}
            className="inline-flex items-center gap-1 rounded-md border border-clinical/15 bg-clinical-soft px-2 py-0.5 text-xs font-medium text-clinical"
          >
            {tag}
            <button
              type="button"
              onClick={() => removeTag(tag)}
              aria-label={`Remove ${tag}`}
              className="rounded hover:bg-clinical/15"
            >
              <X className="h-3 w-3" />
            </button>
          </span>
        ))}
        <input
          type="text"
          value={draft}
          aria-label={ariaLabel}
          onChange={(e) => setDraft(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === ",") {
              e.preventDefault();
              addTag(draft);
            } else if (e.key === "Backspace" && !draft && values.length > 0) {
              removeTag(values[values.length - 1]);
            }
          }}
          placeholder={values.length === 0 ? placeholder : "Add another…"}
          className="min-w-[120px] flex-1 bg-transparent text-[13px] text-ink placeholder:text-ink-3 focus:outline-none"
        />
        {draft.trim() && (
          <button
            type="button"
            onClick={() => addTag(draft)}
            aria-label="Add item"
            className="rounded-md border border-rule bg-well p-1 text-ink-2 hover:bg-wash"
          >
            <Plus className="h-3 w-3" />
          </button>
        )}
      </div>

      {remainingSuggestions.length > 0 && (
        <div className="flex flex-wrap items-center gap-1">
          {remainingSuggestions.map((s) => (
            <button
              key={s}
              type="button"
              onClick={() => addTag(s)}
              className="rounded-md border border-dashed border-rule-strong px-2 py-0.5 text-[11px] text-ink-2 transition-colors hover:border-clinical hover:bg-clinical-soft hover:text-clinical"
            >
              + {s}
            </button>
          ))}
        </div>
      )}
    </div>
  );
};
