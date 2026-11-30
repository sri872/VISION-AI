import React from "react";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import KnowledgeAssistantPage from "@/app/rag/page";

describe("KnowledgeAssistantPage", () => {
  beforeEach(() => {
    global.fetch = jest.fn((url: RequestInfo | URL) => {
      const target = String(url);
      if (target.endsWith("/api/rag/health")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            status: "ok",
            embedding_model: "sentence-transformers/all-MiniLM-L6-v2",
            semantic_available: true,
            retrieval_mode: "HYBRID",
            lexical_weight: 0.4,
            semantic_weight: 0.6,
            total_indexed_chunks: 4,
            document_chunks_indexed: 2,
            vision_chunks_indexed: 2,
            llm_provider: "LOCAL_EXTRACTIVE_RAG",
            llm_available: false,
          }),
        } as Response);
      }
      if (target.endsWith("/api/rag/history") || target.endsWith("/api/documents") || target.endsWith("/api/vision/analyses")) {
        return Promise.resolve({ ok: true, json: async () => [] } as Response);
      }
      if (target.endsWith("/api/rag/query")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            id: "q-1",
            question: "What does the helmet policy say?",
            answer: "Section 129 mandates helmets [C1].",
            answer_status: "GROUNDED",
            retrieval_mode: "HYBRID",
            generation_provider: "LOCAL_EXTRACTIVE_RAG",
            citations: [
              {
                citation_id: "C1",
                source_category: "DOCUMENT",
                source_type: "DOCUMENT_CHUNK",
                source_id: "doc-1",
                filename: "policy.pdf",
                page_number: 1,
                extraction_method: "pdf",
                reliability_status: "CONFIRMED",
              },
            ],
            retrieved_evidence: [
              {
                knowledge_chunk_id: "kc-1",
                citation_id: "C1",
                source_type: "DOCUMENT_CHUNK",
                filename: "policy.pdf",
                content: "Section 129 mandates protective headgear.",
                lexical_score: 0.5,
                semantic_score: 0.8,
                hybrid_score: 0.68,
                reliability_status: "CONFIRMED",
                page_number: 1,
              },
            ],
            verification_summary: {
              overall_status: "SUPPORTED",
              total_claims: 1,
              supported_claims: 1,
              partially_supported: 0,
              unsupported_claims: 0,
              contradicted_claims: 0,
              factual_consistency_score: 1.0,
            },
            latency_ms: 42.5,
            created_at: "2026-11-30T00:00:00Z",
          }),
        } as Response);
      }
      return Promise.resolve({ ok: false, status: 404, json: async () => ({}) } as Response);
    }) as jest.Mock;
  });

  afterEach(() => {
    jest.resetAllMocks();
  });

  it("renders Knowledge Assistant and submits a grounded query", async () => {
    render(<KnowledgeAssistantPage />);
    expect(screen.getByText(/Multimodal Knowledge Assistant/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText("HYBRID")).toBeInTheDocument();
    });

    const input = screen.getByLabelText(/Ask a grounded question/i);
    fireEvent.change(input, { target: { value: "What does the helmet policy say?" } });
    fireEvent.click(screen.getByRole("button", { name: /Ask Assistant/i }));

    await waitFor(() => {
      expect(screen.getByText("GROUNDED")).toBeInTheDocument();
      expect(screen.getByText(/Section 129 mandates helmets/i)).toBeInTheDocument();
      expect(screen.getAllByText(/policy\.pdf/i).length).toBeGreaterThanOrEqual(1);
    });
  });
});
