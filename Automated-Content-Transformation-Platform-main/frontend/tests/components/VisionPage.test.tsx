import React from "react";
import { render, screen, waitFor, fireEvent } from "@testing-library/react";
import VisionPage from "@/app/vision/page";

describe("VisionPage", () => {
  beforeEach(() => {
    global.fetch = jest.fn((url: RequestInfo | URL) => {
      const target = String(url);
      if (target.endsWith("/api/vision/health")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            status: "ok",
            detector_status: "MODEL_NOT_CONFIGURED",
            detector_model_name: null,
            detector_classes: ["motorcycle", "rider", "helmet", "no_helmet", "number_plate"],
            ocr_available: true,
            ocr_engine: "EasyOCR",
            device: "cpu",
            mps_available: false,
            cuda_available: false,
          }),
        } as Response);
      }
      if (target.endsWith("/api/vision/analyses")) {
        return Promise.resolve({
          ok: true,
          json: async () => [],
        } as Response);
      }
      if (target.endsWith("/api/vision/ocr")) {
        return Promise.resolve({
          ok: true,
          json: async () => ({
            id: "test-ocr-1",
            analysis_type: "OCR_ONLY",
            original_filename: "plate.png",
            file_type: "png",
            file_hash: "abc",
            processing_status: "COMPLETED",
            model_status: "OCR_ONLY",
            confidence_threshold: 0.0,
            detections: [],
            ocr_results: [
              {
                source_type: "FULL_IMAGE",
                plate_text: "UNREADABLE",
                confidence: 0.0,
                is_unreadable: true,
                low_confidence: true,
              },
            ],
            violations: [],
            summary: {},
            timeline: [],
            evidence_artifacts: [],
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

  it("renders Vision & OCR page and shows model unavailable status", async () => {
    render(<VisionPage />);
    expect(screen.getByText(/Vision & Number Plate OCR/i)).toBeInTheDocument();

    await waitFor(() => {
      expect(screen.getByText("MODEL_NOT_CONFIGURED")).toBeInTheDocument();
    });
    expect(screen.getByText("EasyOCR")).toBeInTheDocument();
  });

  it("runs standalone OCR and renders UNREADABLE result", async () => {
    render(<VisionPage />);
    await waitFor(() => {
      expect(screen.getByText("MODEL_NOT_CONFIGURED")).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole("button", { name: /Standalone OCR/i }));
    const fileInput = screen.getByLabelText(/Upload media file/i);
    const file = new File(["fake-bytes"], "plate.png", { type: "image/png" });
    fireEvent.change(fileInput, { target: { files: [file] } });

    const runBtn = screen.getByRole("button", { name: /Run OCR/i });
    fireEvent.click(runBtn);

    await waitFor(() => {
      expect(screen.getAllByText("UNREADABLE").length).toBeGreaterThanOrEqual(1);
    });
  });
});
