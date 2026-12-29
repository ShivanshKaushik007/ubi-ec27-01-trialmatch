import React, { useEffect, useState } from "react";
import { AlertTriangle } from "lucide-react";
import { toast } from "sonner";
import { apiRequest } from "@/api/client";
import type { Patient } from "@/types/api";
import { cn } from "@/lib/cn";
import { CLINICAL_LAB_FIELDS, isCatalogLabKey } from "@/lib/labs";
import { AnimatedTabs } from "@/components/ui/AnimatedTabs";
import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Drawer } from "@/components/ui/Drawer";
import { FieldLabel, Input, Select, Textarea } from "@/components/ui/Input";
import { StatefulButton, type StatefulButtonState } from "@/components/ui/StatefulButton";
import { TagInput } from "@/components/ui/TagInput";

const DIAGNOSIS_SUGGESTIONS = [
  "Asthma",
  "Type 2 Diabetes",
  "Breast Cancer",
  "Hypertension",
];

type LabMode = "structured" | "json";

export interface PatientFormDrawerProps {
  open: boolean;
  onOpenChange: (open: boolean) => void;
  patient: Patient | null;
  highlightLabKey?: string | null;
  onSaved: () => void;
}

export const PatientFormDrawer: React.FC<PatientFormDrawerProps> = ({
  open,
  onOpenChange,
  patient,
  highlightLabKey,
  onSaved,
}) => {
  const [displayName, setDisplayName] = useState("");
  const [age, setAge] = useState("45");
  const [sex, setSex] = useState<"MALE" | "FEMALE" | "OTHER">("FEMALE");
  const [diagnoses, setDiagnoses] = useState<string[]>(["Asthma"]);
  const [medications, setMedications] = useState<string[]>(["Albuterol inhaler"]);
  const [city, setCity] = useState("Lucknow");
  const [country, setCountry] = useState("India");
  const [latitude, setLatitude] = useState("26.8467");
  const [longitude, setLongitude] = useState("80.9462");
  const [labsObj, setLabsObj] = useState<Record<string, unknown>>({
    fev1_pct_predicted: 68,
    smoker_status: "never",
  });
  const [labMode, setLabMode] = useState<LabMode>("structured");
  const [rawJson, setRawJson] = useState("");
  const [saveError, setSaveError] = useState<string | null>(null);
  const [btnState, setBtnState] = useState<StatefulButtonState>("idle");

  useEffect(() => {
    if (!open) return;
    setSaveError(null);
    setBtnState("idle");
    const shouldUseJson = Boolean(highlightLabKey && !isCatalogLabKey(highlightLabKey));
    setLabMode(shouldUseJson ? "json" : "structured");
    if (patient) {
      setDisplayName(patient.display_name);
      setAge(String(patient.age));
      setSex(patient.sex);
      setDiagnoses(patient.diagnoses || []);
      setMedications(patient.current_medications || []);
      setCity(patient.city || "");
      setCountry(patient.country);
      setLatitude(
        patient.latitude !== null && patient.latitude !== undefined
          ? String(patient.latitude)
          : ""
      );
      setLongitude(
        patient.longitude !== null && patient.longitude !== undefined
          ? String(patient.longitude)
          : ""
      );
      const copy = { ...(patient.lab_flags || {}) };
      setLabsObj(copy);
      setRawJson(JSON.stringify(copy, null, 2));
    } else {
      const defaults = { fev1_pct_predicted: 68, smoker_status: "never" };
      setDisplayName("");
      setAge("45");
      setSex("FEMALE");
      setDiagnoses(["Asthma"]);
      setMedications(["Albuterol inhaler"]);
      setCity("Lucknow");
      setCountry("India");
      setLatitude("26.8467");
      setLongitude("80.9462");
      setLabsObj(defaults);
      setRawJson(JSON.stringify(defaults, null, 2));
    }
  }, [open, patient, highlightLabKey]);

  useEffect(() => {
    if (!open || !highlightLabKey || !isCatalogLabKey(highlightLabKey) || labMode !== "structured") {
      return;
    }
    const timer = window.setTimeout(() => {
      const el = document.getElementById(`lab-${highlightLabKey}`);
      if (el) {
        el.scrollIntoView({ behavior: "smooth", block: "center" });
        el.focus();
      }
    }, 220);
    return () => window.clearTimeout(timer);
  }, [open, highlightLabKey, labMode]);

  const handleModeChange = (next: LabMode) => {
    setSaveError(null);
    if (next === "json") {
      setRawJson(JSON.stringify(labsObj, null, 2));
      setLabMode("json");
    } else {
      try {
        const parsed = JSON.parse(rawJson || "{}");
        if (parsed && typeof parsed === "object" && !Array.isArray(parsed)) {
          setLabsObj(parsed as Record<string, unknown>);
          setLabMode("structured");
        } else {
          setSaveError("Lab flags JSON must be an object (key-value pairs).");
        }
      } catch {
        setSaveError("Fix invalid JSON before switching to Structured mode.");
      }
    }
  };

  const updateLabField = (key: string, value: unknown) => {
    setLabsObj((prev) => {
      const next = { ...prev };
      if (value === "" || value === null || value === undefined) {
        delete next[key];
      } else {
        next[key] = value;
      }
      return next;
    });
  };

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSaveError(null);

    let finalLabs = labsObj;
    if (labMode === "json") {
      try {
        const parsed = JSON.parse(rawJson || "{}");
        if (!parsed || typeof parsed !== "object" || Array.isArray(parsed)) {
          setSaveError("Lab flags JSON must be an object.");
          return;
        }
        finalLabs = parsed as Record<string, unknown>;
      } catch {
        setSaveError('Lab flags must be valid JSON (e.g. {"hba1c_pct": 8.2}).');
        return;
      }
    }

    const payload = {
      display_name: displayName.trim(),
      age: Number(age),
      sex,
      diagnoses,
      current_medications: medications,
      city: city.trim() || null,
      country: country.trim(),
      latitude: latitude.trim() ? Number(latitude) : null,
      longitude: longitude.trim() ? Number(longitude) : null,
      lab_flags: finalLabs,
      is_synthetic: true,
    };

    setBtnState("loading");
    try {
      if (patient) {
        await apiRequest(`/patients/${patient.id}`, {
          method: "PATCH",
          body: JSON.stringify(payload),
        });
        toast.success(`Updated synthetic profile "${payload.display_name}".`);
      } else {
        await apiRequest("/patients", {
          method: "POST",
          body: JSON.stringify(payload),
        });
        toast.success(`Created synthetic profile "${payload.display_name}".`);
      }
      setBtnState("success");
      onSaved();
      window.setTimeout(() => onOpenChange(false), 180);
    } catch (err) {
      setSaveError(err instanceof Error ? err.message : "Failed to save patient.");
      setBtnState("idle");
    }
  };

  return (
    <Drawer
      open={open}
      onOpenChange={onOpenChange}
      size="xl"
      title={patient ? "Edit Synthetic Patient" : "New Synthetic Patient"}
      description="De-identified synthetic profiles only (enforced by Pydantic Literal[True] & PostgreSQL CHECK)."
      footer={
        <div className="flex items-center justify-end gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => onOpenChange(false)}
            disabled={btnState === "loading"}
          >
            Cancel
          </Button>
          <StatefulButton
            type="submit"
            form="patient-drawer-form"
            size="sm"
            state={btnState}
            loadingLabel="Saving…"
            successLabel="Saved"
          >
            Save Profile
          </StatefulButton>
        </div>
      }
    >
      <form id="patient-drawer-form" onSubmit={handleSave} className="space-y-6">
        <section className="space-y-3">
          <p className="eyebrow text-[10px] text-ink-3">Identity &amp; Demographics</p>
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="sm:col-span-2">
              <FieldLabel htmlFor="pt-name">Display name</FieldLabel>
              <Input
                id="pt-name"
                required
                minLength={2}
                placeholder="e.g. Synthetic Case 201"
                value={displayName}
                onChange={(e) => setDisplayName(e.target.value)}
              />
            </div>
            <div>
              <FieldLabel htmlFor="pt-age">Age (years)</FieldLabel>
              <Input
                id="pt-age"
                required
                type="number"
                min={0}
                max={120}
                value={age}
                onChange={(e) => setAge(e.target.value)}
                className="font-data"
              />
            </div>
            <div>
              <FieldLabel htmlFor="pt-sex">Sex</FieldLabel>
              <Select
                id="pt-sex"
                value={sex}
                onChange={(e) =>
                  setSex(e.target.value as "MALE" | "FEMALE" | "OTHER")
                }
              >
                <option value="FEMALE">FEMALE</option>
                <option value="MALE">MALE</option>
                <option value="OTHER">OTHER</option>
              </Select>
            </div>
            <div>
              <FieldLabel htmlFor="pt-city">City</FieldLabel>
              <Input
                id="pt-city"
                placeholder="Lucknow"
                value={city}
                onChange={(e) => setCity(e.target.value)}
              />
            </div>
            <div>
              <FieldLabel htmlFor="pt-country">Country</FieldLabel>
              <Input
                id="pt-country"
                required
                placeholder="India"
                value={country}
                onChange={(e) => setCountry(e.target.value)}
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <FieldLabel htmlFor="pt-lat">Latitude (optional)</FieldLabel>
              <Input
                id="pt-lat"
                placeholder="26.8467"
                value={latitude}
                onChange={(e) => setLatitude(e.target.value)}
                className="font-data"
              />
            </div>
            <div>
              <FieldLabel htmlFor="pt-lng">Longitude (optional)</FieldLabel>
              <Input
                id="pt-lng"
                placeholder="80.9462"
                value={longitude}
                onChange={(e) => setLongitude(e.target.value)}
                className="font-data"
              />
            </div>
          </div>
        </section>

        <section className="space-y-4 border-t border-rule-soft pt-5">
          <p className="eyebrow text-[10px] text-ink-3">Clinical Context</p>
          <div>
            <FieldLabel>Diagnoses</FieldLabel>
            <TagInput
              values={diagnoses}
              onChange={setDiagnoses}
              suggestions={DIAGNOSIS_SUGGESTIONS}
              placeholder="Add diagnosis and press Enter…"
              ariaLabel="Add diagnosis"
            />
          </div>
          <div>
            <FieldLabel>Current medications</FieldLabel>
            <TagInput
              values={medications}
              onChange={setMedications}
              placeholder="e.g. Metformin, Albuterol inhaler…"
              ariaLabel="Add medication"
            />
          </div>
        </section>

        <section className="space-y-3 border-t border-rule-soft pt-5">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div>
              <p className="eyebrow text-[10px] text-ink-3">
                Clinical Lab Flags (Agent Rules)
              </p>
              <p className="mt-0.5 text-xs text-ink-3">
                Missing values surface automatically as <span className="font-data">missing_lab</span> during screening.
              </p>
            </div>
            <AnimatedTabs
              layoutId="patient-lab-mode"
              value={labMode}
              onChange={handleModeChange}
              tabs={[
                { value: "structured", label: "Structured" },
                { value: "json", label: "Raw JSON" },
              ]}
            />
          </div>

          {highlightLabKey && (
            <div
              className="flex items-center gap-2 rounded-lg border border-caution/30 bg-caution-soft px-3 py-2 text-xs text-caution"
              role="status"
            >
              <AlertTriangle className="h-3.5 w-3.5 shrink-0" />
              <span>
                Add missing screening value for{" "}
                <span className="font-data font-semibold">{highlightLabKey}</span>
                {isCatalogLabKey(highlightLabKey)
                  ? " (highlighted below) and save the profile."
                  : " in Raw JSON mode below and save the profile."}
              </span>
            </div>
          )}

          {labMode === "structured" ? (
            <div className="grid grid-cols-1 gap-3 rounded-xl border border-rule-soft bg-well/50 p-3.5 sm:grid-cols-2">
              {CLINICAL_LAB_FIELDS.map((field) => {
                const rawVal = labsObj[field.key];
                const strVal =
                  rawVal === null || rawVal === undefined ? "" : String(rawVal);
                const isHighlighted = highlightLabKey === field.key;
                const isFilled = strVal.trim() !== "";

                return (
                  <div
                    key={field.key}
                    className={cn(
                      isHighlighted &&
                        "rounded-lg border p-2.5 transition-colors",
                      isHighlighted &&
                        (isFilled
                          ? "border-positive/40 bg-positive-soft/50 ring-2 ring-positive/15"
                          : "border-caution/50 bg-caution-soft/60 ring-2 ring-caution/20")
                    )}
                  >
                    <div className="mb-1 flex items-center justify-between gap-2">
                      <FieldLabel htmlFor={`lab-${field.key}`} className="mb-0">
                        {field.label}
                        {field.unit && (
                          <span className="font-data ml-1 text-[10px] text-ink-3">
                            ({field.unit})
                          </span>
                        )}
                      </FieldLabel>
                      {isHighlighted && (
                        <Badge variant={isFilled ? "positive" : "caution"} className="text-[10px]">
                          {isFilled ? "Filled" : "Missing"}
                        </Badge>
                      )}
                    </div>
                    {field.kind === "number" ? (
                      <Input
                        id={`lab-${field.key}`}
                        type="number"
                        step={field.step}
                        placeholder={field.placeholder}
                        value={strVal}
                        onChange={(e) =>
                          updateLabField(
                            field.key,
                            e.target.value === "" ? "" : Number(e.target.value)
                          )
                        }
                        className="font-data"
                      />
                    ) : field.kind === "select" ? (
                      <Select
                        id={`lab-${field.key}`}
                        value={strVal}
                        onChange={(e) => updateLabField(field.key, e.target.value)}
                      >
                        <option value="">Not recorded</option>
                        {field.options?.map((opt) => (
                          <option key={opt} value={opt}>
                            {opt}
                          </option>
                        ))}
                      </Select>
                    ) : (
                      <Select
                        id={`lab-${field.key}`}
                        value={strVal}
                        onChange={(e) =>
                          updateLabField(
                            field.key,
                            e.target.value === ""
                              ? ""
                              : e.target.value === "true"
                          )
                        }
                      >
                        <option value="">Not recorded</option>
                        <option value="true">Yes (true)</option>
                        <option value="false">No (false)</option>
                      </Select>
                    )}
                  </div>
                );
              })}
            </div>
          ) : (
            <Textarea
              rows={9}
              value={rawJson}
              onChange={(e) => setRawJson(e.target.value)}
              className="font-data text-xs"
              aria-label="Lab flags JSON"
            />
          )}
        </section>

        {saveError && (
          <div
            role="alert"
            className="rounded-lg border border-critical/25 bg-critical-soft px-3 py-2 text-xs text-critical"
          >
            {saveError}
          </div>
        )}
      </form>
    </Drawer>
  );
};
