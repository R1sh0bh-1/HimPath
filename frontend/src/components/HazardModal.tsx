"use client";

import { useState } from "react";
import { Camera, X } from "lucide-react";
import { submitHazardReport } from "@/lib/api";
import { HazardPin, SegmentRisk } from "@/lib/types";

interface HazardModalProps {
  corridorId: string;
  anchorSegment: SegmentRisk | null;
  onClose: () => void;
  onCreated: (pin: HazardPin) => void;
}

export default function HazardModal({
  corridorId,
  anchorSegment,
  onClose,
  onCreated,
}: HazardModalProps) {
  const [notes, setNotes] = useState("Glazed black ice on shaded bend near portal");
  const [imageBase64, setImageBase64] = useState<string | null>(null);
  const [submitting, setSubmitting] = useState(false);

  function handleFileChange(e: React.ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => setImageBase64(String(reader.result || ""));
    reader.readAsDataURL(file);
  }

  async function handleSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitting(true);
    try {
      const created = await submitHazardReport({
        corridor_id: corridorId,
        lat: anchorSegment?.lat ?? 32.354,
        lon: anchorSegment?.lon ?? 77.136,
        notes,
        image_base64: imageBase64,
      });
      onCreated(created);
      onClose();
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <div className="fixed inset-0 z-[1200] flex items-center justify-center bg-black/75 p-4">
      <div className="w-full max-w-md rounded-2xl border border-slate-700 bg-slate-900 p-5 shadow-2xl">
        <div className="mb-4 flex items-center justify-between">
          <h3 className="flex items-center gap-2 text-base font-semibold text-slate-100">
            <Camera className="h-4 w-4 text-sky-400" />
            Snap &amp; Verify Road Hazard
          </h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1 text-slate-400 hover:bg-slate-800 hover:text-slate-100"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="rounded-lg border border-slate-800 bg-slate-950 p-3 text-xs text-slate-400">
            Pin location: km {anchorSegment?.km_marker ?? 0} (
            {(anchorSegment?.lat ?? 32.354).toFixed(4)}, {(anchorSegment?.lon ?? 77.136).toFixed(4)}
            ). Photos run through Amazon Rekognition privacy checks and expire in DynamoDB after 3
            hours.
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">
              Road photo (optional)
            </label>
            <input
              type="file"
              accept="image/*"
              onChange={handleFileChange}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 p-2 text-xs text-slate-300"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-slate-300">
              Condition note
            </label>
            <textarea
              rows={3}
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 p-2.5 text-xs text-slate-100"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full rounded-lg bg-sky-500 py-2.5 text-xs font-semibold text-slate-950 hover:bg-sky-400 disabled:opacity-50"
          >
            {submitting ? "Verifying with Bedrock & Rekognition..." : "Verify & Pin Hazard (3h TTL)"}
          </button>
        </form>
      </div>
    </div>
  );
}
