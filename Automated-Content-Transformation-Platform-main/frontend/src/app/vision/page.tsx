"use client";

import React, { useEffect, useState, useCallback } from "react";
import {
  ScanEye,
  Upload,
  AlertTriangle,
  CheckCircle2,
  XCircle,
  HelpCircle,
  FileImage,
  Video,
  Type,
  RefreshCw,
  Download,
  Clock,
} from "lucide-react";
import { cn, formatBytes } from "@/lib/utils";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface VisionHealth {
  status: string;
  detector_status: string;
  detector_model_name: string | null;
  detector_classes: string[];
  ocr_available: boolean;
  ocr_engine: string;
  device: string;
  mps_available: boolean;
  cuda_available: boolean;
}

interface DetectionItem {
  class_id: number;
  class_name: string;
  confidence: number;
  bbox: number[];
  frame_index?: number | null;
  timestamp_sec?: number | null;
}

interface OCRResultItem {
  source_type: string;
  plate_text: string;
  confidence: number;
  is_unreadable: boolean;
  low_confidence: boolean;
  crop_bbox?: number[] | null;
  frame_index?: number | null;
  timestamp_sec?: number | null;
}

interface ViolationItem {
  rider_index?: number | null;
  motorcycle_index?: number | null;
  plate_index?: number | null;
  status: string;
  helmet_status: string;
  confidence: number;
  plate_text?: string | null;
  plate_confidence?: number | null;
  rationale: string;
  evidence_refs: string[];
  frame_index?: number | null;
  timestamp_sec?: number | null;
}

interface EvidenceArtifact {
  name: string;
  content_type: string;
  size_bytes: number;
  url: string;
}

interface TimelineEntry {
  frame_index: number;
  timestamp_sec: number;
  detection_count: number;
  violation_count: number;
  ocr_plates: string[];
}

interface VisionAnalysis {
  id: string;
  analysis_type: string;
  original_filename: string;
  file_type: string;
  file_hash: string;
  processing_status: string;
  model_status: string;
  model_name?: string | null;
  confidence_threshold: number;
  detections: DetectionItem[];
  ocr_results: OCRResultItem[];
  violations: ViolationItem[];
  summary: Record<string, unknown>;
  timeline: TimelineEntry[];
  evidence_artifacts: EvidenceArtifact[];
  error_message?: string | null;
  created_at: string;
}

type Mode = "IMAGE" | "VIDEO" | "OCR_ONLY";

export default function VisionPage() {
  const [health, setHealth] = useState<VisionHealth | null>(null);
  const [analyses, setAnalyses] = useState<VisionAnalysis[]>([]);
  const [activeResult, setActiveResult] = useState<VisionAnalysis | null>(null);
  const [mode, setMode] = useState<Mode>("IMAGE");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [confidence, setConfidence] = useState<number>(0.35);
  const [enableOcr, setEnableOcr] = useState<boolean>(true);
  const [frameInterval, setFrameInterval] = useState<number>(15);
  const [loading, setLoading] = useState<boolean>(false);
  const [error, setError] = useState<string | null>(null);

  const fetchHealthAndHistory = useCallback(async () => {
    try {
      const [hRes, aRes] = await Promise.all([
        fetch(`${API_BASE}/api/vision/health`),
        fetch(`${API_BASE}/api/vision/analyses`),
      ]);
      if (hRes.ok) {
        setHealth(await hRes.json());
      }
      if (aRes.ok) {
        setAnalyses(await aRes.json());
      }
    } catch {
      setError("Could not connect to Vision backend service.");
    }
  }, []);

  useEffect(() => {
    fetchHealthAndHistory();
  }, [fetchHealthAndHistory]);

  const handleAnalyze = async () => {
    if (!selectedFile) {
      setError("Please select a file before running analysis.");
      return;
    }
    setLoading(true);
    setError(null);

    try {
      const formData = new FormData();
      formData.append("file", selectedFile);

      let endpoint = `${API_BASE}/api/vision/analyze/image`;
      if (mode === "IMAGE") {
        formData.append("confidence", confidence.toString());
        formData.append("enable_ocr", enableOcr.toString());
      } else if (mode === "VIDEO") {
        endpoint = `${API_BASE}/api/vision/analyze/video`;
        formData.append("confidence", confidence.toString());
        formData.append("frame_interval", frameInterval.toString());
        formData.append("enable_ocr", enableOcr.toString());
      } else {
        endpoint = `${API_BASE}/api/vision/ocr`;
      }

      const res = await fetch(endpoint, {
        method: "POST",
        body: formData,
      });

      if (!res.ok) {
        const errBody = await res.json().catch(() => null);
        const msg = errBody?.error?.message || `Analysis request failed (HTTP ${res.status}).`;
        throw new Error(msg);
      }

      const data: VisionAnalysis = await res.json();
      setActiveResult(data);
      await fetchHealthAndHistory();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Vision analysis failed.");
    } finally {
      setLoading(false);
    }
  };

  const renderViolationBadge = (status: string) => {
    switch (status) {
      case "CONFIRMED_VIOLATION":
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-red-500/15 text-red-400 border border-red-500/30">
            <XCircle className="w-3 h-3" /> Confirmed Violation
          </span>
        );
      case "POSSIBLE_VIOLATION":
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-amber-500/15 text-amber-400 border border-amber-500/30">
            <AlertTriangle className="w-3 h-3" /> Possible Violation
          </span>
        );
      case "NO_VIOLATION":
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
            <CheckCircle2 className="w-3 h-3" /> No Violation
          </span>
        );
      case "MODEL_UNAVAILABLE":
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-slate-700/60 text-slate-300 border border-slate-600">
            <AlertTriangle className="w-3 h-3" /> Model Unavailable
          </span>
        );
      default:
        return (
          <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[11px] font-semibold bg-sky-500/15 text-sky-400 border border-sky-500/30">
            <HelpCircle className="w-3 h-3" /> {status.replace(/_/g, " ")}
          </span>
        );
    }
  };

  const annotatedImage = activeResult?.evidence_artifacts.find((a) => a.name === "annotated.png");
  const annotatedVideo = activeResult?.evidence_artifacts.find((a) => a.name === "annotated.mp4");

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2.5">
            <ScanEye className="w-6 h-6 text-sky-400" />
            Vision &amp; Number Plate OCR
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            5-class helmet &amp; motorcycle violation detection, video frame sampling, and EasyOCR plate extraction.
          </p>
        </div>
        <button
          onClick={fetchHealthAndHistory}
          className="inline-flex items-center gap-2 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 border border-slate-700"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh Status
        </button>
      </div>

      {/* Model & OCR Status Banner */}
      {health && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="p-4 rounded-xl bg-[#0c1322] border border-[#1e293b]">
            <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              5-Class Detector Status
            </div>
            <div className="mt-1.5 flex items-center gap-2">
              <span
                className={cn(
                  "px-2 py-0.5 rounded text-xs font-semibold",
                  health.detector_status === "READY"
                    ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                    : "bg-amber-500/15 text-amber-400 border border-amber-500/30"
                )}
              >
                {health.detector_status}
              </span>
              {health.detector_model_name && (
                <span className="text-xs text-slate-300">{health.detector_model_name}</span>
              )}
            </div>
            {health.detector_status !== "READY" && (
              <p className="text-[11px] text-slate-400 mt-2">
                Custom <code>best.pt</code> weights not configured. Standalone OCR and upload validation remain active.
              </p>
            )}
          </div>

          <div className="p-4 rounded-xl bg-[#0c1322] border border-[#1e293b]">
            <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              OCR Engine
            </div>
            <div className="mt-1.5 flex items-center gap-2">
              <span
                className={cn(
                  "px-2 py-0.5 rounded text-xs font-semibold",
                  health.ocr_available
                    ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                    : "bg-red-500/15 text-red-400 border border-red-500/30"
                )}
              >
                {health.ocr_available ? "READY" : "UNAVAILABLE"}
              </span>
              <span className="text-xs text-slate-300">{health.ocr_engine}</span>
            </div>
          </div>

          <div className="p-4 rounded-xl bg-[#0c1322] border border-[#1e293b]">
            <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              Compute Device
            </div>
            <div className="mt-1.5 text-sm font-semibold text-white uppercase">{health.device}</div>
            <p className="text-[11px] text-slate-400 mt-1">
              CUDA: {health.cuda_available ? "Yes" : "No"} · Apple MPS: {health.mps_available ? "Yes" : "No"}
            </p>
          </div>
        </div>
      )}

      {/* Upload & Controls Card */}
      <div className="p-6 rounded-xl bg-[#0c1322] border border-[#1e293b] space-y-5">
        {/* Mode Selector */}
        <div className="flex flex-wrap gap-2">
          {(
            [
              { id: "IMAGE", label: "Image Analysis", icon: FileImage },
              { id: "VIDEO", label: "Video Analysis", icon: Video },
              { id: "OCR_ONLY", label: "Standalone OCR", icon: Type },
            ] as const
          ).map((tab) => {
            const Icon = tab.icon;
            return (
              <button
                key={tab.id}
                onClick={() => {
                  setMode(tab.id);
                  setSelectedFile(null);
                  setError(null);
                }}
                className={cn(
                  "inline-flex items-center gap-2 px-4 py-2 rounded-lg text-xs font-medium border transition-colors",
                  mode === tab.id
                    ? "bg-sky-500/15 text-sky-400 border-sky-500/40"
                    : "bg-slate-900/60 text-slate-400 border-slate-800 hover:text-slate-200"
                )}
              >
                <Icon className="w-4 h-4" />
                {tab.label}
              </button>
            );
          })}
        </div>

        {/* File Picker & Parameters */}
        <div className="grid grid-cols-1 md:grid-cols-2 gap-6 items-start">
          <label className="flex flex-col items-center justify-center p-6 rounded-xl border-2 border-dashed border-slate-700 hover:border-sky-500/50 bg-[#090e1a] cursor-pointer transition-colors">
            <Upload className="w-7 h-7 text-sky-400 mb-2" />
            <span className="text-xs font-medium text-slate-200">
              {selectedFile ? selectedFile.name : `Select ${mode === "VIDEO" ? "video (.mp4, .mov, .avi)" : "image (.jpg, .png, .webp)"}`}
            </span>
            {selectedFile && (
              <span className="text-[11px] text-slate-400 mt-1">{formatBytes(selectedFile.size)}</span>
            )}
            <input
              type="file"
              aria-label="Upload media file"
              accept={mode === "VIDEO" ? "video/*" : "image/*"}
              className="hidden"
              onChange={(e) => setSelectedFile(e.target.files?.[0] || null)}
            />
          </label>

          <div className="space-y-4">
            {mode !== "OCR_ONLY" && (
              <>
                <div>
                  <div className="flex justify-between text-xs text-slate-300 mb-1">
                    <span>Detection Confidence Threshold</span>
                    <span className="font-mono text-sky-400">{confidence.toFixed(2)}</span>
                  </div>
                  <input
                    type="range"
                    min={0.05}
                    max={0.95}
                    step={0.05}
                    value={confidence}
                    onChange={(e) => setConfidence(parseFloat(e.target.value))}
                    className="w-full accent-sky-500"
                  />
                </div>

                <label className="flex items-center gap-2 text-xs text-slate-300 cursor-pointer">
                  <input
                    type="checkbox"
                    checked={enableOcr}
                    onChange={(e) => setEnableOcr(e.target.checked)}
                    className="rounded border-slate-700 bg-slate-900 accent-sky-500"
                  />
                  Run EasyOCR on detected number plates
                </label>
              </>
            )}

            {mode === "VIDEO" && (
              <div>
                <label className="block text-xs text-slate-300 mb-1">Frame Sampling Interval</label>
                <select
                  value={frameInterval}
                  onChange={(e) => setFrameInterval(Number(e.target.value))}
                  className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-2 text-xs text-slate-200"
                >
                  <option value={5}>Every 5 frames</option>
                  <option value={15}>Every 15 frames (Default)</option>
                  <option value={30}>Every 30 frames</option>
                </select>
              </div>
            )}

            <button
              onClick={handleAnalyze}
              disabled={loading || !selectedFile}
              className="w-full py-2.5 px-4 rounded-lg bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-white text-xs font-semibold transition-colors"
            >
              {loading ? "Processing..." : `Run ${mode === "OCR_ONLY" ? "OCR" : mode === "VIDEO" ? "Video Analysis" : "Image Analysis"}`}
            </button>
          </div>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-xs text-red-400 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </div>

      {/* Active Analysis Results */}
      {activeResult && (
        <div className="p-6 rounded-xl bg-[#0c1322] border border-[#1e293b] space-y-6">
          <div className="flex flex-wrap items-center justify-between gap-3 border-b border-slate-800 pb-4">
            <div>
              <h2 className="text-base font-semibold text-white">{activeResult.original_filename}</h2>
              <p className="text-[11px] text-slate-400">
                Type: {activeResult.analysis_type} · Status: {activeResult.processing_status} · Model: {activeResult.model_status}
              </p>
            </div>
            {annotatedVideo && (
              <a
                href={`${API_BASE}${annotatedVideo.url}`}
                className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-sky-600 hover:bg-sky-500 text-xs text-white font-medium"
              >
                <Download className="w-3.5 h-3.5" />
                Download Annotated MP4
              </a>
            )}
          </div>

          {activeResult.error_message && (
            <div className="p-3 rounded-lg bg-amber-500/10 border border-amber-500/30 text-xs text-amber-300">
              {activeResult.error_message}
            </div>
          )}

          {annotatedImage && (
            <div className="rounded-lg overflow-hidden border border-slate-800 bg-black/40 max-w-2xl">
              <img
                src={`${API_BASE}${annotatedImage.url}`}
                alt="Annotated detection evidence"
                className="w-full h-auto"
              />
            </div>
          )}

          {/* Violation Assessments */}
          {activeResult.violations.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Violation Assessments
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {activeResult.violations.map((v, idx) => (
                  <div key={idx} className="p-3.5 rounded-lg bg-[#090e1a] border border-slate-800 space-y-1.5">
                    <div className="flex items-center justify-between">
                      {renderViolationBadge(v.status)}
                      <span className="text-[11px] font-mono text-slate-400">
                        conf: {v.confidence.toFixed(2)}
                      </span>
                    </div>
                    <p className="text-xs text-slate-300">{v.rationale}</p>
                    {v.plate_text && (
                      <div className="text-[11px] text-sky-400 font-mono">
                        Plate: {v.plate_text}
                      </div>
                    )}
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* OCR Results */}
          {activeResult.ocr_results.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                OCR Results
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
                {activeResult.ocr_results.map((ocr, idx) => (
                  <div key={idx} className="p-3.5 rounded-lg bg-[#090e1a] border border-slate-800 flex items-center justify-between">
                    <div>
                      <div className="text-sm font-mono font-bold text-white">{ocr.plate_text}</div>
                      <div className="text-[11px] text-slate-400">
                        Source: {ocr.source_type} · Confidence: {(ocr.confidence * 100).toFixed(1)}%
                      </div>
                    </div>
                    <div className="flex gap-1.5">
                      {ocr.is_unreadable && (
                        <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-red-500/15 text-red-400 border border-red-500/30">
                          UNREADABLE
                        </span>
                      )}
                      {!ocr.is_unreadable && ocr.low_confidence && (
                        <span className="px-2 py-0.5 rounded text-[10px] font-semibold bg-amber-500/15 text-amber-400 border border-amber-500/30">
                          LOW CONFIDENCE
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Detections Table */}
          {activeResult.detections.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Detections ({activeResult.detections.length})
              </h3>
              <div className="overflow-x-auto rounded-lg border border-slate-800">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-900/80 text-slate-400">
                    <tr>
                      <th className="px-3 py-2">Class</th>
                      <th className="px-3 py-2">Confidence</th>
                      <th className="px-3 py-2">Bounding Box</th>
                      <th className="px-3 py-2">Frame / Time</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800 text-slate-300">
                    {activeResult.detections.map((d, idx) => (
                      <tr key={idx}>
                        <td className="px-3 py-2 font-medium text-white">{d.class_name}</td>
                        <td className="px-3 py-2 font-mono">{(d.confidence * 100).toFixed(1)}%</td>
                        <td className="px-3 py-2 font-mono text-[11px]">[{d.bbox.join(", ")}]</td>
                        <td className="px-3 py-2 text-[11px]">
                          {d.frame_index != null ? `Frame ${d.frame_index} (${d.timestamp_sec}s)` : "Still Image"}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}

          {/* Video Timeline */}
          {activeResult.timeline.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400 flex items-center gap-1.5">
                <Clock className="w-3.5 h-3.5" /> Video Observation Timeline
              </h3>
              <div className="max-h-56 overflow-y-auto rounded-lg border border-slate-800 divide-y divide-slate-800 bg-[#090e1a]">
                {activeResult.timeline.map((t, idx) => (
                  <div key={idx} className="px-3 py-2 text-xs flex items-center justify-between text-slate-300">
                    <span className="font-mono text-sky-400">
                      Frame {t.frame_index} ({t.timestamp_sec}s)
                    </span>
                    <span>
                      Detections: {t.detection_count} · Violations: {t.violation_count}
                    </span>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Previous Analyses */}
      <div className="p-6 rounded-xl bg-[#0c1322] border border-[#1e293b] space-y-3">
        <h2 className="text-sm font-semibold text-white">Previous Vision &amp; OCR Analyses</h2>
        {analyses.length === 0 ? (
          <p className="text-xs text-slate-400">No analyses recorded yet.</p>
        ) : (
          <div className="divide-y divide-slate-800">
            {analyses.map((a) => (
              <button
                key={a.id}
                onClick={() => setActiveResult(a)}
                className="w-full py-2.5 px-2 flex items-center justify-between text-left hover:bg-slate-800/40 rounded transition-colors"
              >
                <div>
                  <div className="text-xs font-medium text-white">{a.original_filename}</div>
                  <div className="text-[11px] text-slate-400">
                    {a.analysis_type} · {a.processing_status} · {a.model_status}
                  </div>
                </div>
                <span className="text-[11px] text-sky-400">Inspect</span>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
