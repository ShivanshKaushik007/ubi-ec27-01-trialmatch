import React, { Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { Bookmark, BookmarkPlus, Clock, Network, Search, X } from "lucide-react";
import { apiRequest, buildQuery } from "@/api/client";
import type {
  MeshExpansionInfo,
  PaginatedMeta,
  Patient,
  SavedSearch,
  SavedSearchListResponse,
  SavedSearchRunResponse,
  TrialFilterOptions,
  TrialMapSitesResponse,
  TrialSearchHit,
} from "@/types/api";
import { EmptyState, ErrorState, LoadingState } from "@/components/States";
import { StaggerReveal } from "@/components/motion/StaggerReveal";
import { PatientContextBar } from "@/components/domain/PatientContextBar";
import { TrialPeekDrawer } from "@/components/domain/TrialPeekDrawer";
import { MeshExpansionBanner } from "@/components/trials/MeshExpansionBanner";
import { SaveSearchModal } from "@/components/trials/SaveSearchModal";
import { SavedSearchesDrawer } from "@/components/trials/SavedSearchesDrawer";
import { TrialMatchCard } from "@/components/trials/TrialMatchCard";
import { AnimatedTabs } from "@/components/ui/AnimatedTabs";
import { Button } from "@/components/ui/Button";
import { Input, Select } from "@/components/ui/Input";
import { PaginationBar } from "@/components/ui/PaginationBar";

const TrialSitesMap = React.lazy(() => import("@/components/trials/TrialSitesMap"));

type TrialsViewMode = "list" | "map";

interface TrialSearchResp {
  items: TrialSearchHit[];
  meta: PaginatedMeta;
  search_time_ms: number;
  mesh_expansion?: MeshExpansionInfo | null;
}

const PAGE_SIZE = 20;
const MAP_SITE_LIMIT = 500;

export const TrialsPage: React.FC = () => {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const [patients, setPatients] = useState<Patient[]>([]);
  const [filters, setFilters] = useState<TrialFilterOptions>({
    conditions: [],
    phases: [],
    countries: [],
    distance_bands: [],
    mesh_categories: [],
  });

  const [patientId, setPatientId] = useState(searchParams.get("patient_id") || "");
  const [condition, setCondition] = useState(searchParams.get("condition") || "");
  const [phase, setPhase] = useState(searchParams.get("phase") || "");
  const [country, setCountry] = useState(searchParams.get("country") || "");
  const [distanceBand, setDistanceBand] = useState(searchParams.get("distance_band") || "");
  const [qInput, setQInput] = useState(searchParams.get("q") || "");
  const [debouncedQ, setDebouncedQ] = useState((searchParams.get("q") || "").trim());
  const [expandMesh, setExpandMesh] = useState(searchParams.get("expand_mesh") !== "0");
  const [viewMode, setViewMode] = useState<TrialsViewMode>(
    searchParams.get("view") === "map" ? "map" : "list"
  );
  const [mapBbox, setMapBbox] = useState<string | null>(null);
  const [mapZoom, setMapZoom] = useState<number>(2);
  const drilldownTimerRef = useRef<number | null>(null);
  const [page, setPage] = useState(1);

  const [hits, setHits] = useState<TrialSearchHit[]>([]);
  const [meta, setMeta] = useState<PaginatedMeta | null>(null);
  const [searchMs, setSearchMs] = useState<number | null>(null);
  const [meshExpansion, setMeshExpansion] = useState<MeshExpansionInfo | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [peekNct, setPeekNct] = useState<string | null>(null);

  const [mapData, setMapData] = useState<TrialMapSitesResponse | null>(null);
  const [mapLoading, setMapLoading] = useState(false);
  const [mapError, setMapError] = useState<string | null>(null);

  const [savedSearches, setSavedSearches] = useState<SavedSearch[]>([]);
  const [saveModalOpen, setSaveModalOpen] = useState(false);
  const [savedDrawerOpen, setSavedDrawerOpen] = useState(false);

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
      apiRequest<SavedSearchListResponse>("/saved-searches?page=1&page_size=50").catch(
        () => ({ items: [] as SavedSearch[] })
      ),
    ])
      .then(([pts, opts, saved]) => {
        setPatients(pts.items);
        setFilters(opts);
        setSavedSearches(saved.items);
      })
      .catch(() => {
        /* surface API errors through the search call */
      });
  }, []);

  // Clear manual map viewport bbox & zoom whenever primary query filters change
  useEffect(() => {
    setMapBbox(null);
    setMapZoom(2);
  }, [patientId, condition, phase, country, distanceBand, debouncedQ, expandMesh]);

  useEffect(() => {
    return () => {
      if (drilldownTimerRef.current !== null) {
        window.clearTimeout(drilldownTimerRef.current);
      }
    };
  }, []);

  const handleViewportDrilldown = useCallback(
    (nextBbox: string, nextZoom: number, immediate = false) => {
      if (drilldownTimerRef.current !== null) {
        window.clearTimeout(drilldownTimerRef.current);
        drilldownTimerRef.current = null;
      }
      const apply = () => {
        setMapBbox(nextBbox);
        setMapZoom(nextZoom);
      };
      if (immediate) {
        apply();
      } else {
        drilldownTimerRef.current = window.setTimeout(apply, 240);
      }
    },
    []
  );

  // Keep filter state shareable via URL query params (FR-G01, FR-S01, FR-S02)
  useEffect(() => {
    const next = new URLSearchParams();
    if (patientId) next.set("patient_id", patientId);
    if (condition) next.set("condition", condition);
    if (phase) next.set("phase", phase);
    if (country) next.set("country", country);
    if (distanceBand) next.set("distance_band", distanceBand);
    if (debouncedQ) next.set("q", debouncedQ);
    if (!expandMesh) next.set("expand_mesh", "0");
    if (viewMode === "map") next.set("view", "map");
    setSearchParams(next, { replace: true });
  }, [patientId, condition, phase, country, distanceBand, debouncedQ, expandMesh, viewMode, setSearchParams]);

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
        expand_mesh: expandMesh,
        page,
        page_size: PAGE_SIZE,
      });
      const resp = await apiRequest<TrialSearchResp>(`/trials/search${qs}`);
      setHits(resp.items);
      setMeta(resp.meta);
      setSearchMs(resp.search_time_ms);
      setMeshExpansion(resp.mesh_expansion ?? null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Trial search failed.");
    } finally {
      setLoading(false);
    }
  }, [condition, phase, country, distanceBand, patientId, debouncedQ, expandMesh, page]);

  const runMapSearch = useCallback(async () => {
    setMapLoading(true);
    setMapError(null);
    try {
      const qs = buildQuery({
        condition,
        phase,
        country,
        distance_band: distanceBand,
        patient_id: patientId || undefined,
        q: debouncedQ,
        expand_mesh: expandMesh,
        bbox: mapBbox || undefined,
        zoom: mapZoom,
        cluster: true,
        limit: MAP_SITE_LIMIT,
      });
      const resp = await apiRequest<TrialMapSitesResponse>(`/trials/map-sites${qs}`);
      setMapData(resp);
      setMeshExpansion(resp.mesh_expansion ?? null);
    } catch (err) {
      setMapError(err instanceof Error ? err.message : "Failed to load trial site map.");
    } finally {
      setMapLoading(false);
    }
  }, [condition, phase, country, distanceBand, patientId, debouncedQ, expandMesh, mapBbox, mapZoom]);

  useEffect(() => {
    if (viewMode === "list") {
      void runSearch();
    } else {
      void runMapSearch();
    }
  }, [viewMode, runSearch, runMapSearch]);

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
    setMapBbox(null);
    setMapZoom(2);
    setPage(1);
  };

  const applySavedSearch = (item: SavedSearch) => {
    const f = item.filters || {};
    setPatientId(item.patient_id ? String(item.patient_id) : "");
    setCondition(f.condition || "");
    setPhase(f.phase || "");
    setCountry(f.country || "");
    setDistanceBand(f.distance_band || "");
    setQInput(f.q || "");
    setDebouncedQ((f.q || "").trim());
    setExpandMesh(Boolean(f.expand_mesh));
    setPage(1);
  };

  const handleSavedRunComplete = (res: SavedSearchRunResponse) => {
    setSavedSearches((prev) => [
      res.saved_search,
      ...prev.filter((s) => s.id !== res.saved_search.id),
    ]);
    applySavedSearch(res.saved_search);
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
        <div className="flex flex-wrap items-center gap-2">
          <Button
            variant="outline"
            size="sm"
            onClick={() => setSavedDrawerOpen(true)}
          >
            <Bookmark className="h-3.5 w-3.5 text-clinical" />
            Saved ({savedSearches.length})
          </Button>
          <Button
            variant="outline"
            size="sm"
            onClick={() => setSaveModalOpen(true)}
          >
            <BookmarkPlus className="h-3.5 w-3.5" />
            Save Search
          </Button>
          {viewMode === "list" && searchMs !== null && (
            <div className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-rule bg-surface px-3 py-1.5 text-xs shadow-hairline">
              <Clock className="h-3.5 w-3.5 text-clinical" />
              <span className="font-data font-medium text-ink">
                {(meta?.total ?? 0).toLocaleString()}
              </span>
              <span className="text-ink-3">site hits in</span>
              <span className="font-data font-medium text-clinical">{searchMs} ms</span>
            </div>
          )}
          {viewMode === "map" && mapData && (
            <div className="inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-rule bg-surface px-3 py-1.5 text-xs shadow-hairline">
              <Clock className="h-3.5 w-3.5 text-clinical" />
              <span className="font-data font-medium text-ink">
                {mapData.mappable_sites.toLocaleString()}
              </span>
              <span className="text-ink-3">
                {mapData.mode === "clusters" ? "clustered sites in" : "mapped sites in"}
              </span>
              <span className="font-data font-medium text-clinical">
                {mapData.query_time_ms} ms
              </span>
            </div>
          )}
        </div>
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
              const nextCond = e.target.value;
              setCondition(nextCond);
              // Automatically enable MeSH expansion when a broader category is chosen
              if (
                filters.mesh_categories?.some((cat) => cat.term === nextCond)
              ) {
                setExpandMesh(true);
              }
              setPage(1);
            }}
          >
            <option value="">All Conditions</option>
            <optgroup label="Core Conditions">
              {filters.conditions.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </optgroup>
            {filters.mesh_categories && filters.mesh_categories.length > 0 && (
              <optgroup label="Broader MeSH Categories">
                {filters.mesh_categories.map((cat) => (
                  <option key={cat.id} value={cat.term}>
                    {cat.term} ({cat.id})
                  </option>
                ))}
              </optgroup>
            )}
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

        <div className="flex flex-wrap items-center justify-between gap-2 border-t border-rule-soft pt-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {activeFilterChips.length > 0 ? (
              <>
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
              </>
            ) : (
              <span className="text-[11px] text-ink-3">
                Tip: search synonyms like T2DM, HTN, or MeSH IDs (e.g. D001943).
              </span>
            )}
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <AnimatedTabs<TrialsViewMode>
              layoutId="trials-view-mode"
              value={viewMode}
              onChange={(next) => setViewMode(next)}
              tabs={[
                { value: "list", label: "List View" },
                { value: "map", label: "Map View" },
              ]}
            />
            <button
              type="button"
              aria-pressed={expandMesh}
              onClick={() => {
                setExpandMesh((prev) => !prev);
                setPage(1);
              }}
              className={
                expandMesh
                  ? "inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-clinical/30 bg-clinical-soft px-2.5 py-1 text-[11px] font-medium text-clinical transition-colors hover:bg-clinical-soft/80"
                  : "inline-flex shrink-0 items-center gap-1.5 rounded-lg border border-rule bg-well px-2.5 py-1 text-[11px] font-medium text-ink-2 transition-colors hover:border-rule-strong hover:text-ink"
              }
            >
              <Network className="h-3.5 w-3.5" />
              MeSH Broader Match: {expandMesh ? "ON" : "OFF"}
            </button>
          </div>
        </div>
      </div>

      {expandMesh && meshExpansion && meshExpansion.matched_terms.length > 0 && (
        <MeshExpansionBanner
          expansion={meshExpansion}
          onSelectCategory={(term) => {
            setCondition(term);
            setExpandMesh(true);
            setPage(1);
          }}
        />
      )}

      {/* Results */}
      {viewMode === "map" ? (
        mapLoading && !mapData ? (
          <LoadingState label="Plotting recruiting trial sites…" />
        ) : mapError ? (
          <ErrorState message={mapError} onRetry={runMapSearch} />
        ) : !mapData ||
          (mapData.items.length === 0 && !(mapData.clusters && mapData.clusters.length > 0)) ? (
          <EmptyState
            title="No mappable trial sites match these filters"
            subtitle={
              mapBbox
                ? "Try clearing the map area filter or zooming out."
                : "Try clearing a filter or switching to List View to inspect sites missing coordinates."
            }
            action={
              mapBbox ? (
                <Button
                  variant="outline"
                  size="sm"
                  onClick={() => {
                    setMapBbox(null);
                    setMapZoom(2);
                  }}
                >
                  Clear area filter
                </Button>
              ) : activeFilterChips.length > 0 ? (
                <Button variant="outline" size="sm" onClick={clearAllFilters}>
                  Clear all filters
                </Button>
              ) : undefined
            }
          />
        ) : (
          <Suspense fallback={<LoadingState label="Loading interactive map…" />}>
            <div className={mapLoading ? "opacity-80 transition-opacity" : ""}>
              <TrialSitesMap
                mode={mapData.mode}
                serverZoom={mapData.zoom}
                serverClusters={mapData.clusters}
                sites={mapData.items}
                totalMatchingSites={mapData.total_matching_sites}
                mappableSites={mapData.mappable_sites}
                missingCoordsCount={mapData.missing_coords_count}
                truncated={mapData.truncated}
                limit={mapData.limit}
                patientLocation={mapData.patient_location}
                distanceBand={distanceBand || undefined}
                activeBbox={mapBbox}
                fitKey={`${condition}-${phase}-${country}-${distanceBand}-${patientId}-${debouncedQ}-${expandMesh}`}
                onSearchArea={(bbox) => setMapBbox(bbox)}
                onViewportDrilldown={handleViewportDrilldown}
                onClearArea={() => {
                  setMapBbox(null);
                  setMapZoom(2);
                }}
                onPeek={(nct) => setPeekNct(nct)}
                onScreen={(nct) =>
                  navigate(
                    `/eligibility?nct_id=${nct}${patientId ? `&patient_id=${patientId}` : ""}`
                  )
                }
              />
            </div>
          </Suspense>
        )
      ) : loading ? (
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
            triggerKey={`${page}-${condition}-${phase}-${country}-${distanceBand}-${patientId}-${debouncedQ}-${expandMesh}`}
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

      <SaveSearchModal
        open={saveModalOpen}
        onOpenChange={setSaveModalOpen}
        filters={{
          condition: condition || undefined,
          phase: phase || undefined,
          country: country || undefined,
          distance_band: distanceBand || undefined,
          q: debouncedQ || undefined,
          expand_mesh: expandMesh || undefined,
        }}
        activePatient={activePatient}
        onSaved={(saved) =>
          setSavedSearches((prev) => [saved, ...prev.filter((s) => s.id !== saved.id)])
        }
      />

      <SavedSearchesDrawer
        open={savedDrawerOpen}
        onOpenChange={setSavedDrawerOpen}
        items={savedSearches}
        onApply={applySavedSearch}
        onRunComplete={handleSavedRunComplete}
        onDeleted={(id) =>
          setSavedSearches((prev) => prev.filter((s) => s.id !== id))
        }
      />
    </div>
  );
};
