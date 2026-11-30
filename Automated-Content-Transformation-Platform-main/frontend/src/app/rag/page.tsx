"use client";

import React, { useEffect, useState, useCallback } from "react";
import {
  BookOpenCheck,
  Send,
  RefreshCw,
  AlertTriangle,
  CheckCircle2,
  FileText,
  ScanEye,
  ShieldCheck,
  Clock,
} from "lucide-react";
import { cn } from "@/lib/utils";

const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";

interface RAGHealth {
  status: string;
  embedding_model: string;
  semantic_available: boolean;
  retrieval_mode: string;
  lexical_weight: number;
  semantic_weight: number;
  total_indexed_chunks: number;
  document_chunks_indexed: number;
  vision_chunks_indexed: number;
  llm_provider: string;
  llm_available: boolean;
}

interface CitationItem {
  citation_id: string;
  source_category: string;
  source_type: string;
  source_id: string;
  filename: string;
  page_number?: number | null;
  video_timestamp_sec?: number | null;
  extraction_method: string;
  reliability_status: string;
}

interface EvidenceItem {
  knowledge_chunk_id: string;
  citation_id: string;
  source_type: string;
  filename: string;
  content: string;
  lexical_score: number;
  semantic_score: number;
  hybrid_score: number;
  reliability_status: string;
  page_number?: number | null;
  video_timestamp_sec?: number | null;
}

interface VerificationSummary {
  overall_status: string;
  total_claims: number;
  supported_claims: number;
  partially_supported: number;
  unsupported_claims: number;
  contradicted_claims: number;
  factual_consistency_score: number;
}

interface RAGQueryResult {
  id: string;
  question: string;
  answer: string;
  answer_status: string;
  retrieval_mode: string;
  generation_provider: string;
  citations: CitationItem[];
  retrieved_evidence: EvidenceItem[];
  verification_summary: VerificationSummary;
  latency_ms: number;
  created_at: string;
}

interface DocOption {
  id: string;
  title: string;
}

interface VisionOption {
  id: string;
  original_filename: string;
  analysis_type: string;
}

export default function KnowledgeAssistantPage() {
  const [health, setHealth] = useState<RAGHealth | null>(null);
  const [history, setHistory] = useState<RAGQueryResult[]>([]);
  const [docs, setDocs] = useState<DocOption[]>([]);
  const [visions, setVisions] = useState<VisionOption[]>([]);

  const [question, setQuestion] = useState("");
  const [sourceTypes, setSourceTypes] = useState<string[]>(["DOCUMENT", "VISION", "OCR"]);
  const [selectedDocId, setSelectedDocId] = useState<string>("");
  const [selectedVisionId, setSelectedVisionId] = useState<string>("");
  const [activeResult, setActiveResult] = useState<RAGQueryResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadAll = useCallback(async () => {
    try {
      const [hRes, histRes, dRes, vRes] = await Promise.all([
        fetch(`${API_BASE}/api/rag/health`),
        fetch(`${API_BASE}/api/rag/history`),
        fetch(`${API_BASE}/api/documents`),
        fetch(`${API_BASE}/api/vision/analyses`),
      ]);
      if (hRes.ok) setHealth(await hRes.json());
      if (histRes.ok) setHistory(await histRes.json());
      if (dRes.ok) setDocs(await dRes.json());
      if (vRes.ok) setVisions(await vRes.json());
    } catch {
      setError("Could not connect to Hybrid RAG backend.");
    }
  }, []);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const toggleSourceType = (t: string) => {
    setSourceTypes((prev) =>
      prev.includes(t) ? prev.filter((x) => x !== t) : [...prev, t]
    );
  };

  const handleAsk = async (e: React.FormEvent) => {
    e.preventDefault();
    if (question.trim().length < 3) {
      setError("Please enter a question (at least 3 characters).");
      return;
    }
    setLoading(true);
    setError(null);

    try {
      const res = await fetch(`${API_BASE}/api/rag/query`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question: question.trim(),
          source_types: sourceTypes.length > 0 ? sourceTypes : null,
          document_ids: selectedDocId ? [selectedDocId] : null,
          vision_analysis_ids: selectedVisionId ? [selectedVisionId] : null,
          top_k: 5,
          auto_index: true,
        }),
      });
      if (!res.ok) {
        const err = await res.json().catch(() => null);
        throw new Error(err?.error?.message || `Query failed (HTTP ${res.status})`);
      }
      const data: RAGQueryResult = await res.json();
      setActiveResult(data);
      await loadAll();
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to run RAG query.");
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-col md:flex-row md:items-center md:justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-white flex items-center gap-2.5">
            <BookOpenCheck className="w-6 h-6 text-sky-400" />
            Multimodal Knowledge Assistant
          </h1>
          <p className="text-xs text-slate-400 mt-1">
            Hybrid RAG (TF-IDF + local MiniLM embeddings) grounded across uploaded documents, OCR reads, and Vision analyses.
          </p>
        </div>
        <button
          onClick={loadAll}
          className="inline-flex items-center gap-2 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs text-slate-200 border border-slate-700"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh Index
        </button>
      </div>

      {/* RAG Health Banner */}
      {health && (
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
          <div className="p-4 rounded-xl bg-[#0c1322] border border-[#1e293b]">
            <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              Retrieval Mode
            </div>
            <div className="mt-1.5 flex items-center gap-2">
              <span
                className={cn(
                  "px-2 py-0.5 rounded text-xs font-semibold",
                  health.semantic_available
                    ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                    : "bg-amber-500/15 text-amber-400 border border-amber-500/30"
                )}
              >
                {health.retrieval_mode}
              </span>
              <span className="text-[11px] text-slate-400">{health.embedding_model}</span>
            </div>
          </div>

          <div className="p-4 rounded-xl bg-[#0c1322] border border-[#1e293b]">
            <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              Indexed Knowledge
            </div>
            <div className="mt-1.5 text-sm font-semibold text-white">
              {health.total_indexed_chunks} chunks
            </div>
            <div className="text-[11px] text-slate-400">
              Documents: {health.document_chunks_indexed} · Vision/OCR: {health.vision_chunks_indexed}
            </div>
          </div>

          <div className="p-4 rounded-xl bg-[#0c1322] border border-[#1e293b]">
            <div className="text-[11px] uppercase tracking-wider text-slate-400 font-semibold">
              Synthesis Provider
            </div>
            <div className="mt-1.5 text-xs font-mono text-sky-400">{health.llm_provider}</div>
          </div>
        </div>
      )}

      {/* Query Form */}
      <form onSubmit={handleAsk} className="p-6 rounded-xl bg-[#0c1322] border border-[#1e293b] space-y-4">
        <div>
          <label htmlFor="rag-question" className="block text-xs font-semibold text-slate-300 mb-2">
            Ask a grounded question across documents and Vision/OCR evidence
          </label>
          <div className="flex gap-3">
            <input
              id="rag-question"
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="e.g., What does the policy say about helmet violations and what plate OCR was extracted?"
              className="flex-1 rounded-lg bg-[#090e1a] border border-slate-700 px-4 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-sky-500"
            />
            <button
              type="submit"
              disabled={loading}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-lg bg-sky-600 hover:bg-sky-500 disabled:opacity-50 text-xs font-semibold text-white"
            >
              <Send className="w-3.5 h-3.5" />
              {loading ? "Retrieving..." : "Ask Assistant"}
            </button>
          </div>
        </div>

        {/* Source Filters */}
        <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2">
          <div>
            <div className="text-[11px] text-slate-400 mb-1.5 font-medium">Source Types</div>
            <div className="flex flex-wrap gap-2">
              {["DOCUMENT", "VISION", "OCR"].map((t) => (
                <button
                  type="button"
                  key={t}
                  onClick={() => toggleSourceType(t)}
                  className={cn(
                    "px-2.5 py-1 rounded text-[11px] font-medium border",
                    sourceTypes.includes(t)
                      ? "bg-sky-500/15 text-sky-400 border-sky-500/40"
                      : "bg-slate-900 text-slate-400 border-slate-800"
                  )}
                >
                  {t}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1.5 font-medium">Filter Document</label>
            <select
              value={selectedDocId}
              onChange={(e) => setSelectedDocId(e.target.value)}
              className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-1.5 text-xs text-slate-200"
            >
              <option value="">All Documents</option>
              {docs.map((d) => (
                <option key={d.id} value={d.id}>
                  {d.title}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-[11px] text-slate-400 mb-1.5 font-medium">Filter Vision Analysis</label>
            <select
              value={selectedVisionId}
              onChange={(e) => setSelectedVisionId(e.target.value)}
              className="w-full rounded-lg bg-slate-900 border border-slate-700 px-3 py-1.5 text-xs text-slate-200"
            >
              <option value="">All Vision Analyses</option>
              {visions.map((v) => (
                <option key={v.id} value={v.id}>
                  {v.original_filename} ({v.analysis_type})
                </option>
              ))}
            </select>
          </div>
        </div>

        {error && (
          <div className="p-3 rounded-lg bg-red-500/10 border border-red-500/30 text-xs text-red-400 flex items-center gap-2">
            <AlertTriangle className="w-4 h-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}
      </form>

      {/* Active Answer & Evidence */}
      {activeResult && (
        <div className="p-6 rounded-xl bg-[#0c1322] border border-[#1e293b] space-y-5">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-800 pb-3">
            <div className="flex items-center gap-2">
              <span
                className={cn(
                  "inline-flex items-center gap-1 px-2.5 py-0.5 rounded text-xs font-semibold",
                  activeResult.answer_status === "GROUNDED"
                    ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                    : activeResult.answer_status === "INSUFFICIENT_EVIDENCE"
                    ? "bg-slate-700/60 text-slate-300 border border-slate-600"
                    : "bg-amber-500/15 text-amber-400 border border-amber-500/30"
                )}
              >
                <CheckCircle2 className="w-3.5 h-3.5" />
                {activeResult.answer_status}
              </span>
              <span className="text-[11px] px-2 py-0.5 rounded bg-slate-800 text-slate-300">
                {activeResult.retrieval_mode}
              </span>
              <span className="text-[11px] text-slate-400 font-mono">
                {activeResult.latency_ms}ms
              </span>
            </div>

            <div className="flex items-center gap-1.5 text-xs text-emerald-400">
              <ShieldCheck className="w-4 h-4" />
              <span>
                Verification: {activeResult.verification_summary.overall_status} (
                {(activeResult.verification_summary.factual_consistency_score * 100).toFixed(0)}%)
              </span>
            </div>
          </div>

          <div className="whitespace-pre-wrap text-xs leading-relaxed text-slate-200 bg-[#090e1a] p-4 rounded-lg border border-slate-800">
            {activeResult.answer}
          </div>

          {/* Citations */}
          {activeResult.citations.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Source Citations ({activeResult.citations.length})
              </h3>
              <div className="grid grid-cols-1 md:grid-cols-2 gap-2.5">
                {activeResult.citations.map((c) => (
                  <div
                    key={c.citation_id}
                    className="p-3 rounded-lg bg-[#090e1a] border border-slate-800 flex items-start gap-2.5 text-xs"
                  >
                    {c.source_category === "DOCUMENT" ? (
                      <FileText className="w-4 h-4 text-sky-400 shrink-0 mt-0.5" />
                    ) : (
                      <ScanEye className="w-4 h-4 text-amber-400 shrink-0 mt-0.5" />
                    )}
                    <div>
                      <div className="font-semibold text-white">
                        [{c.citation_id}] {c.filename}
                      </div>
                      <div className="text-[11px] text-slate-400">
                        {c.source_type} · {c.extraction_method} · {c.reliability_status}
                        {c.page_number ? ` · Page ${c.page_number}` : ""}
                        {c.video_timestamp_sec != null ? ` · ${c.video_timestamp_sec}s` : ""}
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}

          {/* Retrieved Evidence */}
          {activeResult.retrieved_evidence.length > 0 && (
            <div className="space-y-2">
              <h3 className="text-xs font-semibold uppercase tracking-wider text-slate-400">
                Retrieved Evidence Snippets
              </h3>
              <div className="space-y-2">
                {activeResult.retrieved_evidence.map((ev) => (
                  <div
                    key={ev.knowledge_chunk_id}
                    className="p-3 rounded-lg bg-[#090e1a] border border-slate-800 space-y-1 text-xs"
                  >
                    <div className="flex justify-between text-[11px] text-slate-400">
                      <span className="font-mono text-sky-400">
                        [{ev.citation_id}] {ev.filename}
                      </span>
                      <span className="font-mono">
                        hybrid={ev.hybrid_score.toFixed(3)} (lex={ev.lexical_score.toFixed(2)}, sem={ev.semantic_score.toFixed(2)})
                      </span>
                    </div>
                    <p className="text-slate-300">{ev.content}</p>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Query History */}
      <div className="p-6 rounded-xl bg-[#0c1322] border border-[#1e293b] space-y-3">
        <h2 className="text-sm font-semibold text-white flex items-center gap-2">
          <Clock className="w-4 h-4 text-slate-400" />
          Query History
        </h2>
        {history.length === 0 ? (
          <p className="text-xs text-slate-400">No RAG queries recorded yet.</p>
        ) : (
          <div className="divide-y divide-slate-800">
            {history.map((h) => (
              <button
                key={h.id}
                onClick={() => setActiveResult(h)}
                className="w-full py-2.5 px-2 flex items-center justify-between text-left hover:bg-slate-800/40 rounded transition-colors"
              >
                <div>
                  <div className="text-xs font-medium text-white">{h.question}</div>
                  <div className="text-[11px] text-slate-400">
                    {h.answer_status} · {h.retrieval_mode} · {h.citations.length} citations
                  </div>
                </div>
                <span className="text-[11px] text-sky-400">View</span>
              </button>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
