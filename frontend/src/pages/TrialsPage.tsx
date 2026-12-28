import React, { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Clock, Search, X } from "lucide-react";
import { apiRequest, buildQuery } from "@/api/client";
import type {
  PaginatedMeta,
  Patient,
  TrialFilterOptions,
  TrialSearchHit,
} from "@/types/api";
import { EmptyState, ErrorState, LoadingState } from "@/components/States";
import { StaggerReveal } from "@/components/motion/StaggerReveal";
import { PatientContextBar } from "@/components/domain/PatientContextBar";
import { TrialPeekDrawer } from "@/components/domain/TrialPeekDrawer";
import { TrialMatchCard } from "@/components/trials/TrialMatchCard";
import { Button } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Input";
import { PaginationBar } from "@/components/ui/PaginationBar";

interface TrialSearchResp {
  items: TrialSearchHit[];
  meta: PaginatedMeta;
  search_time_ms: number;
}

const PAGE_SIZE = 20;

export const TrialsPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const [patients, setPatients] = useState<Patient[]>([]);
  const [filters, setFilters] = useState<TrialFilterOptions>({
    conditions: [],
    phases: [],
    countries: [],
    distance_bands: [],
  });

  const [patientId, setPatientId] = useState(searchParams.get("patient_id") || "");
  const [condition, setCondition] = useState("");
  const [phase, setPhase] = useState("");
  const [country, setCountry] = useState("");
  const [distanceBand, setDistanceBand] = useState("");
  const [qInput, setQInput] = useState("");
  const [debouncedQ, setDebouncedQ] = useState("");
  const [page, setPage] = useState(1);

  const [hits, setHits] = useState<TrialSearchHit[]>([]);
  const [meta, setMeta] = useState<PaginatedMeta | null>(null);
  const [searchMs, setSearchMs] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [peekNct, setPeekNct] = useState<string | null>(null);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setDebouncedQ(qInput.trim());
      setPage(1);
    }, 250);
    return () => window.clearTimeout(timer);
  }, [qInput]);

  useEffect(() => {
    Promise.all([
      apiRequest<{ items: Patient[] }>("/patients?page=1&page_size=100"),
      apiRequest<TrialFilterOptions>("/trials/meta/filters"),
    ])
      .then(([pts, opts]) => {
        setPatients(pts.items);
        setFilters(opts);
      })
      .catch(() => {
        /* surface API errors through the search call */
      });
  }, []);

  const runSearch = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const qs = buildQuery({
        condition,
        phase,
        country,
        distance_band: distanceBand,
        patient_id: patientId || undefined,
        q: debouncedQ,
        page,
        page_size: PAGE_SIZE,
      });
      const resp = await apiRequest<TrialSearchResp>(`/trials/search${qs}`);
      setHits(resp.items);
      setMeta(resp.meta);
      setSearchMs(resp.search_time_ms);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Trial search failed.");
    } finally {
      setLoading(false);
    }
  }, [condition, phase, country, distanceBand, patientId, debouncedQ, page]);

  useEffect(() => {
    void runSearch();
  }, [runSearch]);

  const activePatient = useMemo(
    () => patients.find((p) => String(p.id) === patientId) ?? null,
    [patients, patientId]
  );

  const activeFilterChips = [
    condition && { key: "condition", label: `Condition: ${condition}`, clear: () => setCondition("") },
    phase && { key: "phase", label: `Phase: ${phase}`, clear: () => setPhase("") },
    country && { key: "country", label: `Country: ${country}`, clear: () => setCountry("") },
    distanceBand && {
      key: "distance",
      label: `Distance: ${distanceBand}`,
      clear: () => setDistanceBand(""),
    },
    debouncedQ && { key: "q", label: `Query: "${debouncedQ}"`, clear: () => setQInput("") },
  ].filter(Boolean) as Array<{ key: string; label: string; clear: () => void }>;

  const clearAllFilters = () => {
    setCondition("");
    setPhase("");
    setCountry("");
    setDistanceBand("");
    setQInput("");
    setDebouncedQ("");
    setPage(1);
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-col justify-between gap-3 border-b border-rule-soft pb-5 sm:flex-row sm:items-end">
        <div>
          <p className="eyebrow text-[10px] text-ink-3">Gold Trial Search View</p>
          <h1 className="mt-1 font-display text-[26px] font-semibold leading-tight tracking-[-0.02em] text-ink">
            Ranked Trial Match Results
          </h1>
          <p className="mt-1 text-[13px] text-ink-2">
            Transparent non-demographic fit scoring with separate age/sex protocol gate checks and map-ready site coordinates.
          </p>
        </div>
        {searchMs !== null && (
          <div className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-rule bg-surface px-3 py-1.5 text-xs shadow-hairline">
            <Clock className="h-3.5 w-3.5 text-clinical" />
            <span className="font-data font-medium text-ink">
              {(meta?.total ?? 0).toLocaleString()}
            </span>
            <span className="text-ink-3">site hits in</span>
            <span className="font-data font-medium text-clinical">{searchMs} ms</span>
          </div>
        )}
      </div>

      {/* Active patient context banner */}
      {activePatient && (
        <PatientContextBar
          patient={activePatient}
          onClear={() => {
            setPatientId("");
            setPage(1);
          }}
        />
      )}

      {/* Filter toolbar */}
      <div className="space-y-3 rounded-xl border border-rule bg-surface p-4 shadow-hairline">
        <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-2 lg:grid-cols-6">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-ink-3" />
            <Input
              value={qInput}
              onChange={(e) => setQInput(e.target.value)}
              placeholder="Search NCT ID, title, or facility…"
              className="pl-9"
              aria-label="Search trials"
            />
          </div>
          <Select
            aria-label="Select synthetic patient"
            value={patientId}
            onChange={(e) => {
              setPatientId(e.target.value);
              setPage(1);
            }}
          >
            <option value="">No patient selected</option>
            {patients.map((p) => (
              <option key={p.id} value={p.id}>
                {p.display_name} ({p.age}y {p.sex})
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by condition"
            value={condition}
            onChange={(e) => {
              setCondition(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Conditions</option>
            {filters.conditions.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </Select>
          <Select
            aria-label="Filter by phase"
            value={phase}
            onChange={(e) => {
              setPhase(e.target.value);
              setPage(1);
            }}
          >
            <option value="">All Phases</option>
            {filters.phases.map((p) => (
              <option key={p} value={p}>
                {p}
              </option>
            ))}
          </Select>
          <div className="grid grid-cols-2 gap-2">
            <Select
              aria-label="Filter by country"
              value={country}
              onChange={(e) => {
                setCountry(e.target.value);
                setPage(1);
              }}
              className="px-2 text-xs"
            >
              <option value="">Country</option>
              {filters.countries.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </Select>
            <Select
              aria-label="Filter by distance band"
              value={distanceBand}
              onChange={(e) => {
                setDistanceBand(e.target.value);
                setPage(1);
              }}
              className="px-2 text-xs"
            >
              <option value="">Distance</option>
              {filters.distance_bands.map((d) => (
                <option key={d} value={d}>
                  {d}
                </option>
              ))}
            </Select>
          </div>
        </div>

        {activeFilterChips.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 border-t border-rule-soft pt-3">
            <span className="eyebrow mr-1 text-[10px] text-ink-3">Active:</span>
            {activeFilterChips.map((chip) => (
              <button
                key={chip.key}
                type="button"
                onClick={() => {
                  chip.clear();
                  setPage(1);
                }}
                className="inline-flex items-center gap-1 rounded-md border border-rule bg-well px-2 py-0.5 text-[11px] font-medium text-ink transition-colors hover:border-rule-strong hover:bg-wash"
              >
                {chip.label}
                <X className="h-3 w-3 text-ink-3" />
              </button>
            ))}
            <button
              type="button"
              onClick={clearAllFilters}
              className="ml-1 text-[11px] font-medium text-clinical hover:underline"
            >
              Clear all
            </button>
          </div>
        )}
      </div>

      {/* Results */}
      {loading ? (
        <LoadingState variant="cards" label="Searching Gold trial_search_view…" />
      ) : error ? (
        <ErrorState message={error} onRetry={runSearch} />
      ) : hits.length === 0 ? (
        <EmptyState
          title="No recruiting trials match these filters"
          subtitle="Try clearing a filter or broadening your search keyword."
          action={
            activeFilterChips.length > 0 ? (
              <Button variant="outline" size="sm" onClick={clearAllFilters}>
                Clear all filters
              </Button>
            ) : undefined
          }
        />
      ) : (
        <div className="space-y-4">
          <StaggerReveal
            triggerKey={`${page}-${condition}-${phase}-${country}-${distanceBand}-${patientId}-${debouncedQ}`}
            selector="[data-trial-card]"
            stepMs={22}
            maxAnimated={10}
            className="space-y-3"
          >
            {hits.map((hit, idx) => (
              <TrialMatchCard
                key={`${hit.nct_id}-${hit.facility}-${idx}`}
                hit={hit}
                onPeek={(nct) => setPeekNct(nct)}
                onScreen={(nct) =>
                  navigate(
                    `/eligibility?nct_id=${nct}${patientId ? `&patient_id=${patientId}` : ""}`
                  )
                }
              />
            ))}
          </StaggerReveal>

          {meta && (
            <PaginationBar
              page={meta.page}
              totalPages={meta.total_pages}
              totalItems={meta.total}
              pageSize={meta.page_size}
              onPageChange={(next) => {
                setPage(next);
                window.scrollTo({ top: 0, behavior: "smooth" });
              }}
              itemLabel="trial site matches"
            />
          )}
        </div>
      )}

      <TrialPeekDrawer
        nctId={peekNct}
        patientId={patientId || undefined}
        onClose={() => setPeekNct(null)}
      />
    </div>
  );
};
