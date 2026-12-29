import "leaflet/dist/leaflet.css";
import React, { useEffect, useMemo, useState } from "react";
import L from "leaflet";
import { CircleMarker, MapContainer, Popup, TileLayer, useMap } from "react-leaflet";
import { WifiOff } from "lucide-react";

export interface SiteMiniMapPoint {
  id: number;
  facility: string;
  city?: string | null;
  state?: string | null;
  country: string;
  site_status?: string;
  latitude?: number | null;
  longitude?: number | null;
}

interface MiniBoundsProps {
  coords: [number, number][];
}

const MiniBoundsFitter: React.FC<MiniBoundsProps> = ({ coords }) => {
  const map = useMap();
  useEffect(() => {
    if (coords.length === 1) {
      map.setView(coords[0], 9, { animate: false });
    } else if (coords.length > 1) {
      map.fitBounds(L.latLngBounds(coords), {
        padding: [24, 24],
        maxZoom: 10,
        animate: false,
      });
    }
  }, [coords, map]);
  return null;
};

/** Compact lazy-loaded preview map rendered inside TrialPeekDrawer's Sites tab (FR-S02). */
const SiteMiniMap: React.FC<{ sites: SiteMiniMapPoint[] }> = ({ sites }) => {
  const [tileErrors, setTileErrors] = useState(0);

  const mappable = useMemo(
    () =>
      sites.filter(
        (s): s is SiteMiniMapPoint & { latitude: number; longitude: number } =>
          typeof s.latitude === "number" &&
          typeof s.longitude === "number" &&
          Number.isFinite(s.latitude) &&
          Number.isFinite(s.longitude) &&
          s.latitude >= -90 &&
          s.latitude <= 90 &&
          s.longitude >= -180 &&
          s.longitude <= 180
      ),
    [sites]
  );

  const coords = useMemo<[number, number][]>(
    () => mappable.map((s) => [s.latitude, s.longitude]),
    [mappable]
  );

  if (!mappable.length) return null;
  const offline = tileErrors >= 2;

  return (
    <div
      className={`trialmatch-map space-y-1.5 ${offline ? "trialmatch-map-offline" : ""}`}
    >
      <div className="flex items-center justify-between text-[11px] text-ink-3">
        <span>
          <strong className="font-data text-ink">{mappable.length}</strong> of{" "}
          <strong className="font-data text-ink">{sites.length}</strong> trial sites plotted
        </span>
        {offline && (
          <span className="inline-flex items-center gap-1 text-caution">
            <WifiOff className="h-3 w-3" />
            Offline grid
          </span>
        )}
      </div>
      <div className="overflow-hidden rounded-lg border border-rule-soft bg-well">
        <MapContainer
          center={coords[0]}
          zoom={4}
          minZoom={1}
          maxZoom={15}
          preferCanvas
          scrollWheelZoom={false}
          className="h-48 w-full"
        >
          <TileLayer
            attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OSM</a>'
            url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
            eventHandlers={{
              tileerror: () => setTileErrors((c) => Math.min(c + 1, 10)),
              tileload: () => setTileErrors(0),
            }}
          />
          <MiniBoundsFitter coords={coords} />
          {mappable.map((site) => (
            <CircleMarker
              key={site.id}
              center={[site.latitude, site.longitude]}
              radius={6}
              pathOptions={{
                color: "#faf9f6",
                weight: 1.5,
                fillColor: "#0f5c52",
                fillOpacity: 0.92,
              }}
            >
              <Popup>
                <div className="p-2.5 pr-6 text-[11px]">
                  <p className="font-semibold text-ink">{site.facility}</p>
                  <p className="mt-0.5 text-ink-3">
                    {[site.city, site.state, site.country].filter(Boolean).join(", ")}
                  </p>
                </div>
              </Popup>
            </CircleMarker>
          ))}
        </MapContainer>
      </div>
    </div>
  );
};

export default SiteMiniMap;
