"use client";

import dynamic from "next/dynamic";
import { useCallback, useEffect, useState } from "react";
import {
  Bot,
  Camera,
  CloudFog,
  Mountain,
  RefreshCw,
  Snowflake,
  Volume2,
} from "lucide-react";
import ConvoyPanel from "@/components/ConvoyPanel";
import ElevationProfile from "@/components/ElevationProfile";
import HazardModal from "@/components/HazardModal";
import {
  askCopilotQuestion,
  fetchCorridors,
  fetchHazards,
  fetchRouteRisk,
  requestVoiceAlert,
} from "@/lib/api";
import {
  CorridorPreset,
  HazardPin,
  RiskLevel,
  RouteAssessment,
  SegmentRisk,
} from "@/lib/types";

const CorridorMap = dynamic(() => import("@/components/CorridorMap"), {
  ssr: false,
  loading: () => (
    <div className="flex h-[380px] items-center justify-center rounded-xl border border-slate-800 bg-slate-950 text-xs text-slate-400">
      Loading winter corridor map...
    </div>
  ),
});

const BADGE_CLASSES: Record<RiskLevel, string> = {
  GREEN: "border-emerald-500/40 bg-emerald-500/15 text-emerald-300",
  AMBER: "border-amber-500/40 bg-amber-500/15 text-amber-300",
  RED: "border-red-500/40 bg-red-500/15 text-red-300",
};

export default function HomePage() {
  const [corridors, setCorridors] = useState<CorridorPreset[]>([]);
  const [selectedId, setSelectedId] = useState("manali-sissu");
  const [scenario, setScenario] = useState<"live" | "sunset_freeze" | "dense_fog">("live");
  const [assessment, setAssessment] = useState<RouteAssessment | null>(null);
  const [selectedSegment, setSelectedSegment] = useState<SegmentRisk | null>(null);
  const [hazards, setHazards] = useState<HazardPin[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [showHazardModal, setShowHazardModal] = useState(false);
  const [voiceLang, setVoiceLang] = useState<"en" | "hi">("en");
  const [voiceStatus, setVoiceStatus] = useState<string | null>(null);

  const [vehicleType, setVehicleType] = useState("hatchback");
  const [hasChains, setHasChains] = useState(false);
  const [question, setQuestion] = useState(
    "Can my hatchback safely cross right now without snow chains?"
  );
  const [copilotAnswer, setCopilotAnswer] = useState<string | null>(null);
  const [copilotMode, setCopilotMode] = useState<string | null>(null);
  const [asking, setAsking] = useState(false);

  const loadCorridor = useCallback(async (id: string, activeScenario: string) => {
    setLoading(true);
    setError(null);
    try {
      const [riskData, hazardData] = await Promise.all([
        fetchRouteRisk(id, activeScenario),
        fetchHazards(id),
      ]);
      setAssessment(riskData);
      setHazards(hazardData.hazards);
      const worst = [...riskData.segments].sort(
        (a, b) =>
          Math.max(b.black_ice_score, b.fog_risk_score) -
          Math.max(a.black_ice_score, a.fog_risk_score)
      )[0];
      setSelectedSegment(worst || riskData.segments[0] || null);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to reach HimPath API");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchCorridors()
      .then((res) => setCorridors(res.corridors))
      .catch(() => setCorridors([]));
  }, []);

  useEffect(() => {
    loadCorridor(selectedId, scenario);
  }, [selectedId, scenario, loadCorridor]);

  async function handlePlayVoice(lang: "en" | "hi") {
    if (!assessment) return;
    setVoiceLang(lang);
    const script = lang === "hi" ? assessment.voice_script_hi : assessment.voice_script_en;
    setVoiceStatus("Preparing audio...");

    try {
      const res = await requestVoiceAlert({
        text: script,
        lang,
        corridor_id: assessment.corridor_id,
      });
      if (res.audio_url) {
        const audio = new Audio(res.audio_url);
        await audio.play();
        setVoiceStatus(`Playing Amazon Polly (${lang.toUpperCase()})`);
        return;
      }
    } catch {
      // Fall back to browser speech synthesis if local server has no S3/Polly config.
    }

    if (typeof window !== "undefined" && "speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(script);
      utter.lang = lang === "hi" ? "hi-IN" : "en-IN";
      window.speechSynthesis.speak(utter);
      setVoiceStatus(`Playing local voice preview (${lang.toUpperCase()})`);
    } else {
      setVoiceStatus(script);
    }
  }

  async function handleAskCopilot(e: React.FormEvent) {
    e.preventDefault();
    if (!question.trim()) return;
    setAsking(true);
    try {
      const res = await askCopilotQuestion({
        question,
        corridor_id: selectedId,
        vehicle_type: vehicleType,
        has_snow_chains: hasChains,
        scenario,
      });
      setCopilotAnswer(res.answer);
      setCopilotMode(res.mode);
    } finally {
      setAsking(false);
    }
  }

  const activeCorridor = corridors.find((c) => c.id === selectedId) || assessment?.corridor;

  return (
    <main className="mx-auto max-w-7xl px-4 py-6 sm:px-6">
      <header className="mb-6 flex flex-col gap-4 border-b border-slate-800 pb-5 md:flex-row md:items-center md:justify-between">
        <div>
          <div className="flex items-center gap-2.5">
            <Snowflake className="h-6 w-6 text-sky-400" />
            <h1 className="text-2xl font-bold tracking-tight text-white">HimPath</h1>
            <span className="rounded-full border border-sky-500/30 bg-sky-500/10 px-2.5 py-0.5 text-xs font-medium text-sky-300">
              Winter Pass &amp; Fog Safety Copilot
            </span>
          </div>
          <p className="mt-1 text-sm text-slate-400">
            Segment-level freeze-thaw black ice, highway fog visibility, and AWS dead-zone convoy
            alerts.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <select
            value={selectedId}
            onChange={(e) => setSelectedId(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-100"
          >
            {corridors.length > 0 ? (
              corridors.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.corridor_type === "mountain" ? "Pass: " : "Highway: "}
                  {c.name}
                </option>
              ))
            ) : (
              <option value="manali-sissu">Pass: Manali -&gt; Atal Tunnel -&gt; Sissu</option>
            )}
          </select>

          <select
            value={scenario}
            onChange={(e) =>
              setScenario(e.target.value as "live" | "sunset_freeze" | "dense_fog")
            }
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-100"
          >
            <option value="live">Live Open-Meteo Telemetry</option>
            <option value="sunset_freeze">Demo: 5 PM Sunset Freeze-Thaw</option>
            <option value="dense_fog">Demo: Dawn Dense Fog (&lt;100m)</option>
          </select>

          <button
            type="button"
            onClick={() => loadCorridor(selectedId, scenario)}
            className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs text-slate-200 hover:bg-slate-800"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
        </div>
      </header>

      {error && (
        <div className="mb-5 rounded-xl border border-red-800 bg-red-950/50 p-4 text-xs text-red-200">
          {error} - Make sure the local backend is running on port 8000 (`uvicorn local_server:app
          --app-dir backend --reload`).
        </div>
      )}

      {assessment && (
        <>
          <section className="mb-6 grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <p className="text-xs text-slate-400">Overall Corridor Risk</p>
              <div className="mt-2 flex items-center justify-between">
                <span
                  className={`rounded-full border px-3 py-1 text-xs font-bold ${
                    BADGE_CLASSES[assessment.overall_risk]
                  }`}
                >
                  {assessment.overall_risk}
                </span>
                <span className="text-[11px] text-slate-500">{assessment.source_mode}</span>
              </div>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <p className="text-xs text-slate-400">Peak Elevation &amp; Min Temp</p>
              <p className="mt-2 flex items-center gap-2 text-lg font-semibold text-white">
                <Mountain className="h-4 w-4 text-sky-400" />
                {Math.round(assessment.peak_elevation_m)}m / {assessment.min_temp_c} C
              </p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <p className="text-xs text-slate-400">Lowest Visibility</p>
              <p className="mt-2 flex items-center gap-2 text-lg font-semibold text-white">
                <CloudFog className="h-4 w-4 text-amber-400" />
                {assessment.min_visibility_m} m
              </p>
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
              <p className="text-xs text-slate-400">Snow Chains &amp; Peak Ice Score</p>
              <p className="mt-2 text-lg font-semibold text-white">
                {assessment.snow_chains_recommended ? "Required" : "Optional"} (
                {Math.round(assessment.max_black_ice_score * 100)}%)
              </p>
            </div>
          </section>

          <div className="grid gap-6 lg:grid-cols-12">
            <div className="space-y-5 lg:col-span-7">
              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
                <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h2 className="text-sm font-semibold text-white">{assessment.corridor_name}</h2>
                    <p className="text-xs text-slate-400">{assessment.summary}</p>
                  </div>
                  <button
                    type="button"
                    onClick={() => setShowHazardModal(true)}
                    className="flex items-center gap-1.5 rounded-lg bg-sky-500 px-3 py-1.5 text-xs font-semibold text-slate-950 hover:bg-sky-400"
                  >
                    <Camera className="h-3.5 w-3.5" />
                    Report Road Photo
                  </button>
                </div>

                <CorridorMap
                  segments={assessment.segments}
                  hazards={hazards}
                  selectedSegment={selectedSegment}
                  onSelectSegment={setSelectedSegment}
                />

                {selectedSegment && (
                  <div className="mt-3 rounded-lg border border-slate-800 bg-slate-950 p-3">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="text-xs font-semibold text-white">
                        km {selectedSegment.km_marker} ({selectedSegment.elevation_m}m):{" "}
                        {selectedSegment.primary_hazard}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[10px] font-bold ${
                          BADGE_CLASSES[selectedSegment.risk_level]
                        }`}
                      >
                        Ice {Math.round(selectedSegment.black_ice_score * 100)}% | Fog{" "}
                        {Math.round(selectedSegment.fog_risk_score * 100)}%
                      </span>
                    </div>
                    <p className="mt-1 text-xs text-slate-300">{selectedSegment.advisory}</p>
                  </div>
                )}
              </div>

              <ElevationProfile
                segments={assessment.segments}
                onSelectSegment={setSelectedSegment}
              />
            </div>

            <div className="space-y-5 lg:col-span-5">
              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
                <div className="mb-3 flex items-center justify-between">
                  <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                    <Volume2 className="h-4 w-4 text-sky-400" />
                    Hands-Free Driver Voice Alert
                  </h3>
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-sky-300">
                    Amazon Polly
                  </span>
                </div>

                <p className="mb-3 rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs text-slate-300">
                  {voiceLang === "hi" ? assessment.voice_script_hi : assessment.voice_script_en}
                </p>

                <div className="flex items-center gap-2">
                  <button
                    type="button"
                    onClick={() => handlePlayVoice("en")}
                    className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs font-medium text-slate-100 hover:bg-slate-800"
                  >
                    Speak English
                  </button>
                  <button
                    type="button"
                    onClick={() => handlePlayVoice("hi")}
                    className="flex-1 rounded-lg bg-sky-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-sky-400"
                  >
                    Speak Hindi
                  </button>
                </div>
                {voiceStatus && <p className="mt-2 text-[11px] text-slate-400">{voiceStatus}</p>}
              </div>

              <ConvoyPanel
                corridorId={assessment.corridor_id}
                deadZoneNote={
                  activeCorridor?.dead_zone_note ||
                  "Trigger automatic SNS alerts if signal drops and check-in expires."
                }
              />

              <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
                <div className="mb-3 flex items-center justify-between">
                  <h3 className="flex items-center gap-2 text-sm font-semibold text-white">
                    <Bot className="h-4 w-4 text-emerald-400" />
                    Strands Route Copilot
                  </h3>
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-emerald-300">
                    Strands + Bedrock
                  </span>
                </div>

                <form onSubmit={handleAskCopilot} className="space-y-2.5">
                  <div className="grid grid-cols-2 gap-2">
                    <select
                      value={vehicleType}
                      onChange={(e) => setVehicleType(e.target.value)}
                      className="rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-100"
                    >
                      <option value="hatchback">Hatchback (FWD)</option>
                      <option value="sedan">Sedan (FWD)</option>
                      <option value="fwd_suv">Compact SUV (FWD)</option>
                      <option value="4x4">4x4 / AWD</option>
                    </select>

                    <label className="flex items-center gap-2 rounded-lg border border-slate-700 bg-slate-950 px-2.5 py-2 text-xs text-slate-200">
                      <input
                        type="checkbox"
                        checked={hasChains}
                        onChange={(e) => setHasChains(e.target.checked)}
                      />
                      Snow chains packed
                    </label>
                  </div>

                  <input
                    value={question}
                    onChange={(e) => setQuestion(e.target.value)}
                    placeholder="Ask about black ice, fog, or departure timing..."
                    className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
                  />

                  <button
                    type="submit"
                    disabled={asking}
                    className="w-full rounded-lg bg-emerald-500 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400 disabled:opacity-50"
                  >
                    {asking ? "Calling Strands telemetry tools..." : "Ask Grounded Copilot"}
                  </button>
                </form>

                {copilotAnswer && (
                  <div className="mt-3 rounded-lg border border-slate-800 bg-slate-950 p-3">
                    <p className="text-xs leading-relaxed text-slate-200">{copilotAnswer}</p>
                    <p className="mt-1.5 text-[10px] text-slate-500">Mode: {copilotMode}</p>
                  </div>
                )}
              </div>
            </div>
          </div>
        </>
      )}

      {showHazardModal && assessment && (
        <HazardModal
          corridorId={assessment.corridor_id}
          anchorSegment={selectedSegment}
          onClose={() => setShowHazardModal(false)}
          onCreated={(pin) => setHazards((prev) => [pin, ...prev])}
        />
      )}
    </main>
  );
}
