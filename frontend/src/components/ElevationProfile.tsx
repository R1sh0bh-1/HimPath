"use client";

import { SegmentRisk } from "@/lib/types";

interface ElevationProfileProps {
  segments: SegmentRisk[];
  onSelectSegment: (seg: SegmentRisk) => void;
}

export default function ElevationProfile({
  segments,
  onSelectSegment,
}: ElevationProfileProps) {
  if (segments.length < 2) return null;

  const minElev = Math.min(...segments.map((s) => s.elevation_m));
  const maxElev = Math.max(...segments.map((s) => s.elevation_m));
  const span = Math.max(50, maxElev - minElev);

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="mb-3 flex items-center justify-between">
        <div>
          <h3 className="text-sm font-semibold text-slate-100">
            Elevation &amp; Freeze-Line Profile
          </h3>
          <p className="text-xs text-slate-400">
            Click any waypoint bar to inspect temperature, visibility, and black-ice score
          </p>
        </div>
        <span className="rounded-md bg-slate-800 px-2.5 py-1 text-xs text-slate-300">
          Peak: {Math.round(maxElev)} m
        </span>
      </div>

      <div className="grid grid-cols-7 gap-2 pt-2">
        {segments.slice(0, 7).map((seg) => {
          const pct = Math.max(18, Math.round(((seg.elevation_m - minElev) / span) * 100));
          const barColor =
            seg.risk_level === "RED"
              ? "bg-red-500/80 hover:bg-red-400"
              : seg.risk_level === "AMBER"
                ? "bg-amber-500/80 hover:bg-amber-400"
                : "bg-emerald-500/80 hover:bg-emerald-400";

          return (
            <button
              key={seg.segment_index}
              type="button"
              onClick={() => onSelectSegment(seg)}
              className="group flex flex-col items-center gap-1.5 text-left"
            >
              <span className="text-[11px] font-medium text-slate-300">
                {seg.adjusted_temp_c.toFixed(1)}C
              </span>
              <div className="flex h-24 w-full items-end rounded-md bg-slate-950/90 p-1">
                <div
                  style={{ height: `${pct}%` }}
                  className={`w-full rounded transition-all ${barColor}`}
                />
              </div>
              <span className="text-[10px] text-slate-400">km {seg.km_marker}</span>
              <span className="text-[10px] text-slate-500">{Math.round(seg.elevation_m)}m</span>
            </button>
          );
        })}
      </div>
    </div>
  );
}
