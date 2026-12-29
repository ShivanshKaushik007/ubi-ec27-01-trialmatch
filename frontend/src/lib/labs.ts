/**
 * Clinical lab catalog mirroring `ai/agent.py` `_LAB_RULES` and
 * `pipelines/generate_synthetic.py` synthetic generators.
 */
export interface LabFieldDef {
  key: string;
  label: string;
  shortLabel: string;
  unit?: string;
  kind: "number" | "select" | "boolean";
  options?: string[];
  step?: string;
  placeholder?: string;
}

export const CLINICAL_LAB_FIELDS: LabFieldDef[] = [
  { key: "hba1c_pct", label: "HbA1c", shortLabel: "HbA1c", unit: "%", kind: "number", step: "0.1", placeholder: "e.g. 7.8" },
  { key: "egfr_ml_min", label: "eGFR", shortLabel: "eGFR", unit: "mL/min", kind: "number", step: "1", placeholder: "e.g. 68" },
  { key: "fev1_pct_predicted", label: "FEV1 (% predicted)", shortLabel: "FEV1", unit: "%", kind: "number", step: "1", placeholder: "e.g. 68" },
  { key: "eosinophils_cells_ul", label: "Blood Eosinophils", shortLabel: "Eos", unit: "cells/µL", kind: "number", step: "10", placeholder: "e.g. 340" },
  { key: "systolic_bp_mmhg", label: "Systolic BP", shortLabel: "SBP", unit: "mmHg", kind: "number", step: "1", placeholder: "e.g. 142" },
  { key: "diastolic_bp_mmhg", label: "Diastolic BP", shortLabel: "DBP", unit: "mmHg", kind: "number", step: "1", placeholder: "e.g. 88" },
  { key: "potassium_meq_l", label: "Serum Potassium", shortLabel: "K+", unit: "mEq/L", kind: "number", step: "0.1", placeholder: "e.g. 4.1" },
  { key: "anc_cells_ul", label: "ANC", shortLabel: "ANC", unit: "cells/µL", kind: "number", step: "100", placeholder: "e.g. 1800" },
  { key: "ecog_score", label: "ECOG Status", shortLabel: "ECOG", kind: "select", options: ["0", "1", "2", "3", "4"] },
  { key: "her2_status", label: "HER2 Status", shortLabel: "HER2", kind: "select", options: ["positive", "negative", "low"] },
  { key: "er_pr_status", label: "ER / PR Status", shortLabel: "ER/PR", kind: "select", options: ["ER+/PR+", "ER+/PR-", "ER-/PR-"] },
  { key: "bmi", label: "BMI", shortLabel: "BMI", unit: "kg/m²", kind: "number", step: "0.1", placeholder: "e.g. 29.4" },
  { key: "fasting_glucose_mg_dl", label: "Fasting Glucose", shortLabel: "FPG", unit: "mg/dL", kind: "number", step: "1", placeholder: "e.g. 140" },
  { key: "smoker_status", label: "Smoker Status", shortLabel: "Smoke", kind: "select", options: ["never", "former", "current"] },
  { key: "prior_biologic", label: "Prior Biologic", shortLabel: "Biologic", kind: "boolean" },
  { key: "prior_chemotherapy", label: "Prior Chemotherapy", shortLabel: "Chemo", kind: "boolean" },
];

const LAB_META_MAP = new Map<string, LabFieldDef>(
  CLINICAL_LAB_FIELDS.map((f) => [f.key, f])
);

export function getLabLabel(key: string): string {
  return LAB_META_MAP.get(key)?.label ?? key.replace(/_/g, " ");
}

export function formatLabChip(key: string, value: string | number | boolean): string {
  const meta = LAB_META_MAP.get(key);
  const name = meta?.shortLabel ?? key;
  if (typeof value === "boolean") return `${name}: ${value ? "Yes" : "No"}`;
  if (meta?.unit) return `${name} ${value} ${meta.unit}`;
  return `${name}: ${value}`;
}

export function computeLabReadiness(labFlags: Record<string, unknown> | undefined): {
  count: number;
  level: 0 | 1 | 2 | 3 | 4;
  label: string;
} {
  const entries = Object.entries(labFlags || {}).filter(
    ([, v]) => v !== null && v !== undefined && String(v).trim() !== ""
  );
  const count = entries.length;
  if (count === 0) return { count, level: 0, label: "Empty" };
  if (count === 1) return { count, level: 1, label: "Sparse" };
  if (count <= 2) return { count, level: 2, label: "Partial" };
  if (count === 3) return { count, level: 3, label: "Good" };
  return { count, level: 4, label: "Ready" };
}

const LEGACY_MISSING_LAB_KEY_MAP: Record<string, string> = {
  "hba1c (%)": "hba1c_pct",
  "fasting glucose (mg/dl)": "fasting_glucose_mg_dl",
  "egfr (ml/min)": "egfr_ml_min",
  "fev1 (% predicted)": "fev1_pct_predicted",
  "blood eosinophils (cells/ul)": "eosinophils_cells_ul",
  "serum potassium (meq/l)": "potassium_meq_l",
  "systolic bp (mmhg)": "systolic_bp_mmhg",
  "diastolic bp (mmhg)": "diastolic_bp_mmhg",
  "anc (cells/ul)": "anc_cells_ul",
  "ecog performance status": "ecog_score",
  "her2 status": "her2_status",
  "er/pr status": "er_pr_status",
  bmi: "bmi",
  "smoker status": "smoker_status",
  "prior biologic": "prior_biologic",
  "prior chemotherapy": "prior_chemotherapy",
};

/**
 * Resolve canonical `patient.lab_flags` key for a criterion's missing lab.
 * Falls back to legacy label/key mapping so older persisted runs still deep-link cleanly.
 */
export function resolveMissingLabKey(
  missingLab?: string | null,
  missingLabKey?: string | null
): string | undefined {
  if (missingLabKey && missingLabKey.trim()) {
    return missingLabKey.trim();
  }
  if (!missingLab || !missingLab.trim()) {
    return undefined;
  }
  const normalized = missingLab.trim().toLowerCase();
  if (LAB_META_MAP.has(normalized)) {
    return normalized;
  }
  return LEGACY_MISSING_LAB_KEY_MAP[normalized];
}

export function isCatalogLabKey(key?: string | null): boolean {
  return Boolean(key && LAB_META_MAP.has(key));
}
