import React, { useCallback, useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Clock, MapPin, Search, ShieldAlert, ShieldCheck } from "lucide-react";
import { apiRequest, buildQuery } from "../api/client";
import type {
  PaginatedMeta,
  Patient,
  TrialFilterOptions,
  TrialSearchHit,
} from "../types/api";
import { EmptyState, ErrorState, LoadingState } from "../components/States";

interface TrialSearchResp {
  items: TrialSearchHit[];
  meta: PaginatedMeta;
  search_time_ms: number;
}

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
  const [q, setQ] = useState("");
  const [hits, setHits] = useState<TrialSearchHit[]>([]);
  const [meta, setMeta] = useState<PaginatedMeta | null>(null);
  const [searchMs, setSearchMs] = useState<number | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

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
        /* surface errors via search call */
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
        q,
        page: 1,
        page_size: 30,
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
  }, [condition, phase, country, distanceBand, patientId, q]);

  useEffect(() => {
    void runSearch();
  }, [runSearch]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col justify-between gap-2 sm:flex-row sm:items-end">
        <div>
          <h1 className="text-2xl font-bold text-slate-900">Ranked Trial Match Results</h1>
          <p className="text-sm text-slate-500">
            Non-demographic fit ranking with separate published age/sex protocol gate checks and map-ready sites.
          </p>
        </div>
        {searchMs !== null && (
          <span className="inline-flex items-center gap-1 rounded-full border border-slate-200 bg-white px-3 py-1 text-xs font-medium text-slate-600">
            <Clock className="h-3.5 w-3.5 text-teal-600" />
            {meta?.total ?? 0} results in {searchMs} ms
          </span>
        )}
      </div>

      {/* Filters */}
      <div className="grid grid-cols-1 gap-3 rounded-xl border border-slate-200 bg-white p-4 sm:grid-cols-2 lg:grid-cols-6">
        <div className="relative lg:col-span-2">
          <Search className="pointer-events-none absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
          <input
            value={q}
            onChange={(e) => setQ(e.target.value)}
            placeholder="Search NCT ID, title, or facility..."
            className="w-full rounded-lg border border-slate-300 py-2 pl-9 pr-3 text-sm"
          />
        </div>
        <select
          value={patientId}
          onChange={(e) => setPatientId(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">No patient selected</option>
          {patients.map((p) => (
            <option key={p.id} value={p.id}>
              {p.display_name} ({p.age}y {p.sex})
            </option>
          ))}
        </select>
        <select
          value={condition}
          onChange={(e) => setCondition(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">All Conditions</option>
          {filters.conditions.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <select
          value={phase}
          onChange={(e) => setPhase(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">All Phases</option>
          {filters.phases.map((p) => (
            <option key={p} value={p}>
              {p}
            </option>
          ))}
        </select>
        <div className="flex gap-2">
          <select
            value={country}
            onChange={(e) => setCountry(e.target.value)}
            className="w-1/2 rounded-lg border border-slate-300 px-2 py-2 text-xs"
          >
            <option value="">Country</option>
            {filters.countries.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
          <select
            value={distanceBand}
            onChange={(e) => setDistanceBand(e.target.value)}
            className="w-1/2 rounded-lg border border-slate-300 px-2 py-2 text-xs"
          >
            <option value="">Distance</option>
            {filters.distance_bands.map((d) => (
              <option key={d} value={d}>
                {d}
              </option>
            ))}
          </select>
        </div>
      </div>

      {/* Results */}
      {loading ? (
        <LoadingState label="Searching Gold trial_search_view..." />
      ) : error ? (
        <ErrorState message={error} onRetry={runSearch} />
      ) : hits.length === 0 ? (
        <EmptyState
          title="No recruiting trials match these filters"
          subtitle="Try clearing a filter or ingesting studies with the pipeline."
        />
      ) : (
        <div className="space-y-3">
          {hits.map((hit, idx) => (
            <div
              key={`${hit.nct_id}-${hit.facility}-${idx}`}
              className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm transition hover:border-teal-300"
            >
              <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-start">
                <div className="space-y-1.5">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-slate-900 px-2 py-0.5 font-mono text-xs font-semibold text-white">
                      {hit.nct_id}
                    </span>
                    <span className="rounded-full bg-teal-50 px-2 py-0.5 text-xs font-medium text-teal-800">
                      {hit.primary_condition}
                    </span>
                    <span className="rounded-full bg-sky-50 px-2 py-0.5 text-xs font-medium text-sky-800">
                      {hit.phases}
                    </span>
                    <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-xs font-medium text-emerald-700">
                      {hit.overall_status}
                    </span>
                  </div>
                  <h3 className="text-base font-semibold text-slate-900">{hit.brief_title}</h3>
                  <div className="flex flex-wrap items-center gap-3 text-xs text-slate-600">
                    <span className="inline-flex items-center gap-1">
                      <MapPin className="h-3.5 w-3.5 text-slate-400" />
                      {hit.facility} · {hit.city ? `${hit.city}, ` : ""}
                      {hit.country}
                      {hit.latitude !== null && hit.longitude !== null
                        ? ` (${hit.latitude?.toFixed(2)}, ${hit.longitude?.toFixed(2)})`
                        : ""}
                    </span>
                    {hit.distance_km !== null && hit.distance_km !== undefined && (
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 font-medium">
                        {hit.distance_km} km ({hit.distance_band})
                      </span>
                    )}
                    <span>
                      Age: {hit.min_age_years ?? "Any"}–{hit.max_age_years ?? "Any"} · Sex: {hit.sex}
                    </span>
                  </div>
                  {hit.protocol_eligible !== null && hit.protocol_eligible !== undefined && (
                    <div
                      className={`inline-flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs ${
                        hit.protocol_eligible
                          ? "bg-emerald-50 text-emerald-800"
                          : "bg-amber-50 text-amber-800"
                      }`}
                    >
                      {hit.protocol_eligible ? (
                        <ShieldCheck className="h-3.5 w-3.5" />
                      ) : (
                        <ShieldAlert className="h-3.5 w-3.5" />
                      )}
                      {hit.protocol_notes.join(" ")}
                    </div>
                  )}
                </div>

                {/* Fit score & action */}
                <div className="flex shrink-0 flex-row items-center gap-3 sm:flex-col sm:items-end">
                  <div className="text-right">
                    <p className="text-[10px] font-semibold uppercase text-slate-500">Fit Score</p>
                    <p className="text-2xl font-bold text-teal-700">{hit.fit_score}</p>
                    <div className="mt-1 h-1.5 w-24 overflow-hidden rounded-full bg-slate-200">
                      <div
                        className="h-full rounded-full bg-teal-600"
                        style={{ width: `${Math.min(100, hit.fit_score)}%` }}
                      />
                    </div>
                  </div>
                  <button
                    onClick={() =>
                      navigate(
                        `/eligibility?nct_id=${hit.nct_id}${patientId ? `&patient_id=${patientId}` : ""}`
                      )
                    }
                    className="rounded-lg bg-slate-900 px-3 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                  >
                    Screen &amp; Explain
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
};
