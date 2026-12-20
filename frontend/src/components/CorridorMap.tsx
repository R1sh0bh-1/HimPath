"use client";

import { useEffect, useRef } from "react";
import L from "leaflet";
import { HazardPin, RiskLevel, SegmentRisk } from "@/lib/types";

interface CorridorMapProps {
  segments: SegmentRisk[];
  hazards: HazardPin[];
  selectedSegment: SegmentRisk | null;
  onSelectSegment: (seg: SegmentRisk) => void;
}

const RISK_COLORS: Record<RiskLevel, string> = {
  GREEN: "#22c55e",
  AMBER: "#f59e0b",
  RED: "#ef4444",
};

export default function CorridorMap({
  segments,
  hazards,
  selectedSegment,
  onSelectSegment,
}: CorridorMapProps) {
  const containerRef = useRef<HTMLDivElement | null>(null);
  const mapRef = useRef<L.Map | null>(null);
  const layerGroupRef = useRef<L.LayerGroup | null>(null);

  useEffect(() => {
    if (!containerRef.current || mapRef.current) return;

    const map = L.map(containerRef.current, {
      zoomControl: true,
      attributionControl: true,
    }).setView([32.35, 77.15], 10);

    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      attribution: "&copy; OpenStreetMap contributors",
      maxZoom: 18,
    }).addTo(map);

    mapRef.current = map;
    layerGroupRef.current = L.layerGroup().addTo(map);

    return () => {
      map.remove();
      mapRef.current = null;
      layerGroupRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    const group = layerGroupRef.current;
    if (!map || !group || segments.length === 0) return;

    group.clearLayers();

    // Draw segment-to-segment polylines colored by the worse endpoint risk.
    for (let i = 0; i < segments.length - 1; i++) {
      const a = segments[i];
      const b = segments[i + 1];
      const segColor =
        a.risk_level === "RED" || b.risk_level === "RED"
          ? RISK_COLORS.RED
          : a.risk_level === "AMBER" || b.risk_level === "AMBER"
            ? RISK_COLORS.AMBER
            : RISK_COLORS.GREEN;

      L.polyline(
        [
          [a.lat, a.lon],
          [b.lat, b.lon],
        ],
        { color: segColor, weight: 6, opacity: 0.9 }
      ).addTo(group);
    }

    // Waypoint circles let the user inspect exact km, elevation, and freeze-thaw risk.
    segments.forEach((seg) => {
      const isSelected = selectedSegment?.segment_index === seg.segment_index;
      const marker = L.circleMarker([seg.lat, seg.lon], {
        radius: isSelected ? 9 : 6,
        color: isSelected ? "#ffffff" : "#0f172a",
        weight: isSelected ? 2.5 : 1.5,
        fillColor: RISK_COLORS[seg.risk_level],
        fillOpacity: 1,
      });

      marker.bindTooltip(
        `km ${seg.km_marker} | ${seg.elevation_m}m | ${seg.adjusted_temp_c} C | ${seg.primary_hazard}`,
        { direction: "top" }
      );
      marker.on("click", () => onSelectSegment(seg));
      marker.addTo(group);
    });

    // Community hazard pins stored with DynamoDB TTL.
    hazards.forEach((haz) => {
      const pin = L.circleMarker([Number(haz.lat), Number(haz.lon)], {
        radius: 10,
        color: "#fde047",
        weight: 2,
        fillColor: "#f97316",
        fillOpacity: 0.85,
      });
      pin.bindPopup(
        `<strong>${haz.condition}</strong> (${Math.round(Number(haz.confidence) * 100)}%)<br/>` +
          `${haz.notes}<br/>` +
          `<small>Confirmations: ${haz.confirmations || 1}</small>`
      );
      pin.addTo(group);
    });

    const bounds = L.latLngBounds(segments.map((s) => [s.lat, s.lon] as [number, number]));
    map.fitBounds(bounds, { padding: [32, 32] });
  }, [segments, hazards, selectedSegment, onSelectSegment]);

  return (
    <div
      ref={containerRef}
      className="relative z-0 isolate h-[380px] w-full rounded-xl border border-slate-800 bg-slate-950"
    />
  );
}
