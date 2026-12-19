"use client";

import { useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Clock, ShieldAlert } from "lucide-react";
import {
  checkinConvoyCrossing,
  pollConvoyCrossing,
  startConvoyCrossing,
} from "@/lib/api";
import { ConvoyCrossing } from "@/lib/types";

interface ConvoyPanelProps {
  corridorId: string;
  deadZoneNote: string;
}

export default function ConvoyPanel({ corridorId, deadZoneNote }: ConvoyPanelProps) {
  const [driverName, setDriverName] = useState("Rishabh");
  const [contact, setContact] = useState("+91-98765-43210");
  const [waitSeconds, setWaitSeconds] = useState(20);
  const [crossing, setCrossing] = useState<ConvoyCrossing | null>(null);
  const [secondsLeft, setSecondsLeft] = useState<number>(0);
  const [loading, setLoading] = useState(false);

  useEffect(() => {
    if (!crossing || crossing.status !== "ACTIVE") return;

    const timer = setInterval(async () => {
      const now = Math.floor(Date.now() / 1000);
      const remaining = Math.max(0, crossing.due_at - now);
      setSecondsLeft(remaining);

      if (remaining === 0) {
        try {
          const updated = await pollConvoyCrossing(crossing.crossing_id);
          setCrossing(updated);
        } catch {
          // Keep current state if polling fails momentarily.
        }
      }
    }, 1000);

    return () => clearInterval(timer);
  }, [crossing]);

  async function handleStart() {
    setLoading(true);
    try {
      const res = await startConvoyCrossing({
        corridor_id: corridorId,
        driver_name: driverName,
        contact,
        wait_seconds: waitSeconds,
      });
      setCrossing(res);
      setSecondsLeft(res.wait_seconds);
    } finally {
      setLoading(false);
    }
  }

  async function handleCheckIn() {
    if (!crossing) return;
    setLoading(true);
    try {
      const res = await checkinConvoyCrossing(crossing.crossing_id);
      setCrossing({ ...crossing, status: res.status });
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="rounded-xl border border-slate-800 bg-slate-900/70 p-4">
      <div className="mb-3 flex items-start justify-between gap-2">
        <div>
          <h3 className="flex items-center gap-2 text-sm font-semibold text-slate-100">
            <ShieldAlert className="h-4 w-4 text-amber-400" />
            Dead-Zone Convoy Check-In Timer
          </h3>
          <p className="mt-1 text-xs text-slate-400">{deadZoneNote}</p>
        </div>
        <span className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-sky-300">
          Step Functions + SNS
        </span>
      </div>

      {!crossing ? (
        <div className="space-y-3">
          <div className="grid grid-cols-2 gap-2">
            <input
              value={driverName}
              onChange={(e) => setDriverName(e.target.value)}
              placeholder="Driver name"
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            />
            <input
              value={contact}
              onChange={(e) => setContact(e.target.value)}
              placeholder="Emergency contact"
              className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            />
          </div>

          <div className="flex items-center gap-2">
            <select
              value={waitSeconds}
              onChange={(e) => setWaitSeconds(Number(e.target.value))}
              className="flex-1 rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-xs text-slate-100"
            >
              <option value={20}>Demo Mode: 20 sec (watch SNS alert trigger)</option>
              <option value={1800}>Standard Pass: 30 min</option>
              <option value={3600}>Long Snow Corridor: 60 min</option>
            </select>
            <button
              type="button"
              onClick={handleStart}
              disabled={loading}
              className="rounded-lg bg-amber-500 px-4 py-2 text-xs font-semibold text-slate-950 hover:bg-amber-400 disabled:opacity-50"
            >
              {loading ? "Starting..." : "Start Crossing"}
            </button>
          </div>
        </div>
      ) : (
        <div className="space-y-3 rounded-lg border border-slate-800 bg-slate-950 p-3">
          <div className="flex items-center justify-between text-xs">
            <span className="text-slate-400">
              ID: <strong className="text-slate-200">{crossing.crossing_id}</strong> ({crossing.driver_name})
            </span>
            {crossing.status === "ACTIVE" && (
              <span className="flex items-center gap-1 font-semibold text-amber-400">
                <Clock className="h-3.5 w-3.5" /> {secondsLeft}s remaining
              </span>
            )}
            {crossing.status === "CHECKED_IN" && (
              <span className="flex items-center gap-1 font-semibold text-emerald-400">
                <CheckCircle2 className="h-3.5 w-3.5" /> Checked In Safely
              </span>
            )}
            {crossing.status === "OVERDUE_ALERT_SENT" && (
              <span className="flex items-center gap-1 font-semibold text-red-400">
                <AlertTriangle className="h-3.5 w-3.5" /> SNS Alert Dispatched
              </span>
            )}
          </div>

          {crossing.alert_message && (
            <p className="rounded border border-red-900/60 bg-red-950/40 p-2 text-xs text-red-200">
              {crossing.alert_message}
            </p>
          )}

          <div className="flex gap-2">
            {crossing.status === "ACTIVE" && (
              <button
                type="button"
                onClick={handleCheckIn}
                disabled={loading}
                className="flex-1 rounded-lg bg-emerald-500 px-3 py-2 text-xs font-semibold text-slate-950 hover:bg-emerald-400"
              >
                Mark Crossed Safely
              </button>
            )}
            <button
              type="button"
              onClick={() => setCrossing(null)}
              className="rounded-lg border border-slate-700 px-3 py-2 text-xs text-slate-300 hover:bg-slate-800"
            >
              Reset
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
