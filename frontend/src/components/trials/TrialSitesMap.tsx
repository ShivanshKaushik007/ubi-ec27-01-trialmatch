import "leaflet/dist/leaflet.css";
import React, { useCallback, useEffect, useMemo, useRef, useState } from "react";
import L from "leaflet";
import Supercluster, {
  type ClusterProperties,
  type PointFeature,
} from "supercluster";
import {
  Circle,
  CircleMarker,
  MapContainer,
  Marker,
  Popup,
  TileLayer,
  Tooltip,
  useMap,
  useMapEvents,
} from "react-leaflet";
import { Layers, LocateFixed, Search, WifiOff, X } from "lucide-react";
import type {
  PatientLocationPoint,
  TrialMapClusterPoint,
  TrialMapSitePoint,
} from "@/types/api";
import { TrialMapPopup } from "@/components/trials/TrialMapPopup";
import { Button } from "@/components/ui/Button";

export interface TrialSitesMapProps {
  mode?: "sites" | "clusters";
  serverZoom?: number | null;
  serverClusters?: TrialMapClusterPoint[];
  sites: TrialMapSitePoint[];
  totalMatchingSites: number;
  mappableSites: number;
  missingCoordsCount: number;
  truncated: boolean;
  limit: number;
  patientLocation?: PatientLocationPoint | null;
  distanceBand?: string;
  activeBbox?: string | null;
  fitKey: string;
  onSearchArea?: (bbox: string) => void;
  onViewportDrilldown?: (bbox: string, zoom: number, immediate?: boolean) => void;
  onClearArea?: () => void;
  onPeek: (nctId: string) => void;
  onScreen: (nctId: string) => void;
}

interface CoordGroup {
  key: string;
  latitude: number;
  longitude: number;
  sites: TrialMapSitePoint[];
}

interface GroupProps {
  groupKey: string;
  group: CoordGroup;
  totalTrials: number;
}

const BAND_RADIUS_METERS: Record<string, number> = {
  "<=50 km": 50_000,
  "51-250 km": 250_000,
  "251-1000 km": 1_000_000,
};

const COLOR_ELIGIBLE = "#0f5c52"; // --accent clinical spruce
const COLOR_CAUTION = "#8a4f08"; // --status-warn
const COLOR_NEUTRAL = "#244f6e"; // --status-info slate blue
const COLOR_PATIENT = "#142b28"; // --surface-editorial forest

function pinColorForSites(groupSites: TrialMapSitePoint[]): string {
  const withGate = groupSites.filter(
    (s) => s.protocol_eligible !== null && s.protocol_eligible !== undefined
  );
  if (!withGate.length) return COLOR_NEUTRAL;
  return withGate.some((s) => s.protocol_eligible === true)
    ? COLOR_ELIGIBLE
    : COLOR_CAUTION;
}

function formatClusterCount(count: number): string {
  if (count >= 10000) return `${Math.round(count / 1000)}k`;
  if (count >= 1000) return `${(count / 1000).toFixed(1).replace(/\.0$/, "")}k`;
  return String(count);
}

function colorForServerCluster(cluster: TrialMapClusterPoint): string {
  if (cluster.eligible_count === 0 && cluster.ineligible_count === 0) {
    return COLOR_NEUTRAL;
  }
  return cluster.eligible_count > 0 ? COLOR_ELIGIBLE : COLOR_CAUTION;
}

function makeClusterIcon(count: number, color: string = COLOR_ELIGIBLE): L.DivIcon {
  const size = count >= 1000 ? 48 : count >= 100 ? 42 : count >= 20 ? 36 : 32;
  const label = formatClusterCount(count);
  return L.divIcon({
    className: "trialmatch-cluster-icon",
    html: `<div style="width:${size}px;height:${size}px;border-radius:9999px;background:${color};color:#f4f2ec;border:2.5px solid #faf9f6;box-shadow:0 4px 12px rgba(20,43,40,0.28);display:flex;align-items:center;justify-content:center;font-family:'JetBrains Mono',monospace;font-size:11px;font-weight:600;">${label}</div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
  });
}

function formatBboxString(bbox: [number, number, number, number]): string {
  const [w, s, e, n] = bbox;
  return [
    Math.max(-180, Math.min(180, w)).toFixed(4),
    Math.max(-90, Math.min(90, s)).toFixed(4),
    Math.max(-180, Math.min(180, e)).toFixed(4),
    Math.max(-90, Math.min(90, n)).toFixed(4),
  ].join(",");
}

function makeMultiPinIcon(count: number, color: string): L.DivIcon {
  return L.divIcon({
    className: "trialmatch-cluster-icon",
    html: `<div style="width:28px;height:28px;border-radius:9999px;background:${color};color:#faf9f6;border:2px solid #faf9f6;box-shadow:0 2px 8px rgba(20,43,40,0.25);display:flex;align-items:center;justify-content:center;font-family:'JetBrains Mono',monospace;font-size:10px;font-weight:600;">${count}</div>`,
    iconSize: [28, 28],
    iconAnchor: [14, 14],
  });
}

const patientIcon = L.divIcon({
  className: "trialmatch-patient-icon",
  html: `<div style="width:20px;height:20px;border-radius:9999px;background:${COLOR_PATIENT};border:3px solid #faf9f6;box-shadow:0 0 0 3px rgba(15,92,82,0.32),0 3px 10px rgba(20,43,40,0.3);display:flex;align-items:center;justify-content:center;"><div style="width:5px;height:5px;border-radius:9999px;background:#f4f2ec;"></div></div>`,
  iconSize: [20, 20],
  iconAnchor: [10, 10],
});

interface ViewportState {
  bbox: [number, number, number, number];
  zoom: number;
}

interface ViewportControllerProps {
  fitKey: string;
  groups: CoordGroup[];
  serverClusters: TrialMapClusterPoint[];
  patientLocation?: PatientLocationPoint | null;
  activeBbox?: string | null;
  resetSignal: number;
  programmaticRef: React.MutableRefObject<boolean>;
  onViewportChange: (vp: ViewportState, userMoved: boolean) => void;
}

const ViewportController: React.FC<ViewportControllerProps> = ({
  fitKey,
  groups,
  serverClusters,
  patientLocation,
  activeBbox,
  resetSignal,
  programmaticRef,
  onViewportChange,
}) => {
  const map = useMap();
  const lastFitKeyRef = useRef<string>("");
  const lastResetRef = useRef<number>(0);

  const emitViewport = useCallback(
    (userMoved: boolean) => {
      const b = map.getBounds();
      onViewportChange(
        {
          bbox: [b.getWest(), b.getSouth(), b.getEast(), b.getNorth()],
          zoom: map.getZoom(),
        },
        userMoved
      );
    },
    [map, onViewportChange]
  );

  useMapEvents({
    moveend: () => {
      emitViewport(!programmaticRef.current);
      programmaticRef.current = false;
    },
    zoomend: () => {
      emitViewport(!programmaticRef.current);
      programmaticRef.current = false;
    },
  });

  useEffect(() => {
    const needsReset = resetSignal !== lastResetRef.current;
    const keyChanged = fitKey !== lastFitKeyRef.current;
    if (!needsReset && (!keyChanged || activeBbox)) {
      if (keyChanged && activeBbox) {
        lastFitKeyRef.current = fitKey;
      }
      return;
    }

    lastFitKeyRef.current = fitKey;
    lastResetRef.current = resetSignal;

    const coords: [number, number][] = [
      ...groups.map((g) => [g.latitude, g.longitude] as [number, number]),
      ...serverClusters.map((c) => [c.latitude, c.longitude] as [number, number]),
    ];
    if (patientLocation) {
      coords.push([patientLocation.latitude, patientLocation.longitude]);
    }

    programmaticRef.current = true;
    if (coords.length === 0) {
      map.setView([20, 0], 2, { animate: false });
    } else if (coords.length === 1) {
      map.setView(coords[0], 9, { animate: false });
    } else {
      map.fitBounds(L.latLngBounds(coords), {
        padding: [42, 42],
        maxZoom: 11,
        animate: false,
      });
    }
    // Emit immediately in case map bounds didn't trigger moveend
    emitViewport(false);
  }, [
    fitKey,
    groups,
    serverClusters,
    patientLocation,
    activeBbox,
    resetSignal,
    map,
    programmaticRef,
    emitViewport,
  ]);

  return null;
};

/**
 * Interactive, clustered Canvas Leaflet map of recruiting trial sites (FR-S02).
 * Supports zoom-aware server-side grid clustering covering 100% of matching sites
 * plus local pin grouping when zoomed into exact coordinates.
 */
const TrialSitesMap: React.FC<TrialSitesMapProps> = ({
  mode = "sites",
  serverZoom = null,
  serverClusters = [],
  sites,
  totalMatchingSites,
  mappableSites,
  missingCoordsCount,
  truncated,
  limit,
  patientLocation,
  distanceBand,
  activeBbox,
  fitKey,
  onSearchArea,
  onViewportDrilldown,
  onClearArea,
  onPeek,
  onScreen,
}) => {
  const mapRef = useRef<L.Map | null>(null);
  const programmaticRef = useRef(false);
  const [viewport, setViewport] = useState<ViewportState>({
    bbox: [-180, -85, 180, 85],
    zoom: 2,
  });
  const [mapMoved, setMapMoved] = useState(false);
  const [resetSignal, setResetSignal] = useState(0);
  const [tileErrors, setTileErrors] = useState(0);
  const isClusterMode = mode === "clusters";

  // Bucket co-located trials at identical coordinates (4 decimals ~= 11m precision)
  const groups = useMemo<CoordGroup[]>(() => {
    const mapByCoord = new Map<string, CoordGroup>();
    for (const s of sites) {
      const key = `${s.latitude.toFixed(4)},${s.longitude.toFixed(4)}`;
      const existing = mapByCoord.get(key);
      if (existing) {
        existing.sites.push(s);
      } else {
        mapByCoord.set(key, {
          key,
          latitude: s.latitude,
          longitude: s.longitude,
          sites: [s],
        });
      }
    }
    return Array.from(mapByCoord.values());
  }, [sites]);

  // Build supercluster index over unique coordinate buckets while summing trial counts
  const index = useMemo(() => {
    const sc = new Supercluster<GroupProps, { totalTrials: number }>({
      radius: 52,
      maxZoom: 13,
      map: (props) => ({ totalTrials: props.totalTrials }),
      reduce: (accumulated, props) => {
        accumulated.totalTrials += props.totalTrials;
      },
    });
    const points: PointFeature<GroupProps>[] = groups.map((g) => ({
      type: "Feature",
      geometry: {
        type: "Point",
        coordinates: [g.longitude, g.latitude],
      },
      properties: {
        groupKey: g.key,
        group: g,
        totalTrials: g.sites.length,
      },
    }));
    sc.load(points);
    return sc;
  }, [groups]);

  const clusters = useMemo(() => {
    const [w, s, e, n] = viewport.bbox;
    const clampedBbox: [number, number, number, number] = [
      Math.max(-180, w),
      Math.max(-85, s),
      Math.min(180, e),
      Math.min(85, n),
    ];
    return index.getClusters(clampedBbox, Math.round(viewport.zoom));
  }, [index, viewport]);

  const handleViewportChange = useCallback(
    (vp: ViewportState, userMoved: boolean) => {
      setViewport(vp);
      if (userMoved) {
        setMapMoved(true);
        // Auto-drill/merge seamlessly when server-side clustering is active or zooming back out
        if (onViewportDrilldown && (isClusterMode || activeBbox)) {
          const nextZoom = Math.round(vp.zoom);
          onViewportDrilldown(formatBboxString(vp.bbox), nextZoom, false);
        }
      }
    },
    [onViewportDrilldown, isClusterMode, activeBbox]
  );

  const handleServerClusterClick = useCallback(
    (cluster: TrialMapClusterPoint) => {
      const map = mapRef.current;
      if (!map) return;

      const [minLon, minLat, maxLon, maxLat] = cluster.bounds;
      const spanLon = Math.abs(maxLon - minLon);
      const spanLat = Math.abs(maxLat - minLat);
      const currentZoom = map.getZoom();

      programmaticRef.current = true;
      map.once("moveend", () => {
        if (!onViewportDrilldown) return;
        const b = map.getBounds();
        onViewportDrilldown(
          formatBboxString([b.getWest(), b.getSouth(), b.getEast(), b.getNorth()]),
          Math.round(map.getZoom()),
          true
        );
      });

      if (spanLon < 0.002 && spanLat < 0.002) {
        // Identical hospital coordinates: jump past detail zoom (10) so exact pins open
        map.setView([cluster.latitude, cluster.longitude], Math.max(currentZoom + 2, 12), {
          animate: true,
        });
      } else {
        const bounds = L.latLngBounds([
          [minLat, minLon],
          [maxLat, maxLon],
        ]);
        const targetZoom = map.getBoundsZoom(bounds, false, L.point(48, 48));
        if (targetZoom <= currentZoom) {
          map.setView([cluster.latitude, cluster.longitude], Math.min(currentZoom + 2, 12), {
            animate: true,
          });
        } else {
          map.fitBounds(bounds, {
            padding: [48, 48],
            maxZoom: 12,
            animate: true,
          });
        }
      }
      setMapMoved(false);
    },
    [onViewportDrilldown]
  );

  const handleSearchThisArea = () => {
    if (!onSearchArea) return;
    setMapMoved(false);
    onSearchArea(formatBboxString(viewport.bbox));
  };

  const radiusMeters = distanceBand ? BAND_RADIUS_METERS[distanceBand] : undefined;
  const offlineMode = tileErrors >= 2;

  return (
    <div
      className={`trialmatch-map space-y-2.5 ${offlineMode ? "trialmatch-map-offline" : ""}`}
      data-testid="trial-sites-map"
    >
      {/* Coverage & legend bar */}
      <div className="flex flex-col justify-between gap-2 rounded-xl border border-rule bg-surface px-4 py-2.5 text-xs shadow-hairline lg:flex-row lg:items-center">
        <div className="flex flex-wrap items-center gap-x-3 gap-y-1">
          {isClusterMode ? (
            <>
              <span className="text-ink-2">
                <strong className="font-data text-ink">
                  {mappableSites.toLocaleString()}
                </strong>{" "}
                of{" "}
                <strong className="font-data text-ink">
                  {totalMatchingSites.toLocaleString()}
                </strong>{" "}
                sites clustered (
                <span className="font-data text-ink">{serverClusters.length}</span>{" "}
                regions
                {sites.length > 0 ? (
                  <>
                    , <span className="font-data text-ink">{sites.length}</span> single
                  </>
                ) : null}
                )
              </span>
              <span className="inline-flex items-center gap-1 rounded-md border border-clinical/25 bg-clinical-soft px-2 py-0.5 text-[11px] font-medium text-clinical">
                <Layers className="h-3 w-3" />
                Server clustered · z{serverZoom ?? Math.round(viewport.zoom)}
              </span>
            </>
          ) : (
            <span className="text-ink-2">
              <strong className="font-data text-ink">{sites.length.toLocaleString()}</strong>{" "}
              of{" "}
              <strong className="font-data text-ink">
                {totalMatchingSites.toLocaleString()}
              </strong>{" "}
              sites plotted
            </span>
          )}
          {missingCoordsCount > 0 && (
            <span className="rounded-md border border-caution/25 bg-caution-soft px-2 py-0.5 text-[11px] font-medium text-caution">
              {missingCoordsCount.toLocaleString()} missing coordinates
            </span>
          )}
          {!isClusterMode && truncated && (
            <span className="rounded-md border border-rule bg-well px-2 py-0.5 text-[11px] text-ink-2">
              Showing top {limit.toLocaleString()} of {mappableSites.toLocaleString()} in view
            </span>
          )}
          {offlineMode && (
            <span className="inline-flex items-center gap-1 rounded-md border border-rule bg-well px-2 py-0.5 text-[11px] text-ink-2">
              <WifiOff className="h-3 w-3 text-caution" />
              Tiles unavailable offline — pins remain interactive
            </span>
          )}
        </div>

        <div className="flex flex-wrap items-center gap-3 text-[11px] text-ink-2">
          <span className="inline-flex items-center gap-1.5">
            <span
              className="h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: COLOR_ELIGIBLE }}
            />
            Eligible
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: COLOR_CAUTION }}
            />
            Gate alert
          </span>
          <span className="inline-flex items-center gap-1.5">
            <span
              className="h-2.5 w-2.5 rounded-full"
              style={{ backgroundColor: COLOR_NEUTRAL }}
            />
            No patient
          </span>
          {patientLocation && (
            <span className="inline-flex items-center gap-1.5">
              <span
                className="h-2.5 w-2.5 rounded-full border-2 border-surface ring-1 ring-clinical"
                style={{ backgroundColor: COLOR_PATIENT }}
              />
              Patient pin
            </span>
          )}
        </div>
      </div>

      {/* Map canvas */}
      <div className="relative overflow-hidden rounded-xl border border-rule bg-well shadow-hairline">
        <MapContainer
          ref={mapRef}
          center={[20, 0]}
          zoom={2}
          minZoom={2}
          maxZoom={18}
          preferCanvas
          scrollWheelZoom
          className="h-[420px] w-full sm:h-[520px] lg:h-[580px]"
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            eventHandlers={{
              tileerror: () => setTileErrors((c) => Math.min(c + 1, 10)),
              tileload: () => setTileErrors(0),
            }}
          />

          <ViewportController
            fitKey={fitKey}
            groups={groups}
            serverClusters={isClusterMode ? serverClusters : []}
            patientLocation={patientLocation}
            activeBbox={activeBbox}
            resetSignal={resetSignal}
            programmaticRef={programmaticRef}
            onViewportChange={handleViewportChange}
          />

          {/* Optional distance-band radius circle around synthetic patient location */}
          {patientLocation && radiusMeters && (
            <Circle
              center={[patientLocation.latitude, patientLocation.longitude]}
              radius={radiusMeters}
              pathOptions={{
                color: COLOR_ELIGIBLE,
                weight: 1.5,
                dashArray: "6 6",
                fillColor: COLOR_ELIGIBLE,
                fillOpacity: 0.06,
              }}
            />
          )}

          {/* Active synthetic patient home pin */}
          {patientLocation && (
            <Marker
              position={[patientLocation.latitude, patientLocation.longitude]}
              icon={patientIcon}
              zIndexOffset={1000}
            >
              <Popup>
                <div className="p-3 pr-7 text-xs">
                  <p className="eyebrow text-[9px] text-clinical">Synthetic Patient Pin</p>
                  <p className="mt-1 font-semibold text-ink">
                    {[patientLocation.city, patientLocation.country]
                      .filter(Boolean)
                      .join(", ")}
                  </p>
                  <p className="font-data mt-0.5 text-[10px] text-ink-3">
                    {patientLocation.latitude.toFixed(3)},{" "}
                    {patientLocation.longitude.toFixed(3)}
                  </p>
                </div>
              </Popup>
            </Marker>
          )}

          {/* Server-side grid clusters (zoomed out, 100% coverage) + isolated single pins */}
          {isClusterMode
            ? serverClusters.map((cluster) => (
                <Marker
                  key={cluster.id}
                  position={[cluster.latitude, cluster.longitude]}
                  icon={makeClusterIcon(
                    cluster.site_count,
                    colorForServerCluster(cluster)
                  )}
                  eventHandlers={{
                    click: () => handleServerClusterClick(cluster),
                  }}
                >
                  <Tooltip direction="top" offset={[0, -16]}>
                    <div className="text-[11px] leading-snug">
                      <p className="font-semibold">{cluster.sample_location}</p>
                      <p className="font-data">
                        {cluster.site_count.toLocaleString()} sites ·{" "}
                        {cluster.trial_count.toLocaleString()} trials
                      </p>
                      <p className="text-[10px] opacity-75">Click to zoom in</p>
                    </div>
                  </Tooltip>
                </Marker>
              ))
            : null}

          {isClusterMode
            ? groups.map((group) => {
                const color = pinColorForSites(group.sites);
                return (
                  <CircleMarker
                    key={group.key}
                    center={[group.latitude, group.longitude]}
                    radius={7}
                    pathOptions={{
                      color: "#faf9f6",
                      weight: 2,
                      fillColor: color,
                      fillOpacity: 0.92,
                    }}
                  >
                    <Popup>
                      <TrialMapPopup
                        sites={group.sites}
                        onPeek={onPeek}
                        onScreen={onScreen}
                      />
                    </Popup>
                  </CircleMarker>
                );
              })
            : clusters.map((feature) => {
                const [lon, lat] = feature.geometry.coordinates;
                const props = feature.properties as
                  | ClusterProperties
                  | GroupProps;

                if ("cluster" in props && props.cluster) {
                  const clusterId = Number(props.cluster_id);
                  const totalCount =
                    (props as unknown as { totalTrials?: number }).totalTrials ??
                    props.point_count;
                  return (
                    <Marker
                      key={`cluster-${clusterId}`}
                      position={[lat, lon]}
                      icon={makeClusterIcon(totalCount)}
                      eventHandlers={{
                        click: () => {
                          const map = mapRef.current;
                          if (!map) return;
                          const targetZoom = Math.min(
                            index.getClusterExpansionZoom(clusterId),
                            16
                          );
                          map.setView([lat, lon], targetZoom, { animate: true });
                        },
                      }}
                    />
                  );
                }

                const { group } = props as GroupProps;
                const color = pinColorForSites(group.sites);

                if (group.sites.length > 1) {
                  return (
                    <Marker
                      key={group.key}
                      position={[lat, lon]}
                      icon={makeMultiPinIcon(group.sites.length, color)}
                    >
                      <Popup>
                        <TrialMapPopup
                          sites={group.sites}
                          onPeek={onPeek}
                          onScreen={onScreen}
                        />
                      </Popup>
                    </Marker>
                  );
                }

                return (
                  <CircleMarker
                    key={group.key}
                    center={[lat, lon]}
                    radius={7}
                    pathOptions={{
                      color: "#faf9f6",
                      weight: 2,
                      fillColor: color,
                      fillOpacity: 0.92,
                    }}
                  >
                    <Popup>
                      <TrialMapPopup
                        sites={group.sites}
                        onPeek={onPeek}
                        onScreen={onScreen}
                      />
                    </Popup>
                  </CircleMarker>
                );
              })}
        </MapContainer>

        {/* Floating map actions */}
        <div className="pointer-events-none absolute right-3 top-3 z-[400] flex flex-wrap items-center justify-end gap-1.5">
          {!isClusterMode && onSearchArea && mapMoved && (
            <Button
              variant="primary"
              size="sm"
              className="pointer-events-auto shadow-overlay"
              onClick={handleSearchThisArea}
            >
              <Search className="h-3.5 w-3.5" />
              Search this area
            </Button>
          )}
          {onClearArea && activeBbox && (
            <Button
              variant="outline"
              size="sm"
              className="pointer-events-auto bg-surface shadow-hairline"
              onClick={() => {
                setMapMoved(false);
                setResetSignal((n) => n + 1);
                onClearArea();
              }}
            >
              <X className="h-3.5 w-3.5" />
              Clear area
            </Button>
          )}
          <Button
            variant="outline"
            size="sm"
            aria-label="Fit map to results"
            className="pointer-events-auto bg-surface shadow-hairline"
            onClick={() => {
              setMapMoved(false);
              setResetSignal((n) => n + 1);
            }}
          >
            <LocateFixed className="h-3.5 w-3.5" />
            <span className="hidden sm:inline">Fit results</span>
          </Button>
        </div>
      </div>
    </div>
  );
};

export default TrialSitesMap;
