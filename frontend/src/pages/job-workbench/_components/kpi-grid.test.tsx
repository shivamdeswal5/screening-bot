import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ScreeningStatus } from "@/common/screening-status.enum";
import type { CandidateResult } from "@/features/candidates/candidates.type";
import { KpiGrid } from "./kpi-grid";

function makeCandidate(id: string, status: ScreeningStatus | null): CandidateResult {
  return {
    candidateId: id,
    jobId: "job-1",
    excelRowNumber: 2,
    name: `Fake Candidate ${id}`,
    email: `${id}@example.test`,
    phone: null,
    resumeUrl: "https://drive.google.com/file/d/fake/view",
    status,
    failedRule: null,
    score: status === ScreeningStatus.RECOMMENDED ? 84 : null,
    reason: "Synthetic test fixture reason",
    missingSkills: [],
    modelName: null,
    promptVersion: null,
    updatedAt: null,
  };
}

describe("KpiGrid", () => {
  it("computes counts and toggles status filter on card click", async () => {
    const user = userEvent.setup();
    const onSelectStatus = vi.fn();
    const results = [
      makeCandidate("c1", ScreeningStatus.RECOMMENDED),
      makeCandidate("c2", ScreeningStatus.RECOMMENDED),
      makeCandidate("c3", ScreeningStatus.NEEDS_REVIEW),
      makeCandidate("c4", ScreeningStatus.REJECTED),
    ];

    render(<KpiGrid allResults={results} activeStatus="all" onSelectStatus={onSelectStatus} />);

    expect(screen.getByText("Total Candidates")).toBeInTheDocument();
    expect(screen.getByText("4")).toBeInTheDocument();
    expect(screen.getByText("50%")).toBeInTheDocument();

    await user.click(screen.getByText("Recommended"));
    expect(onSelectStatus).toHaveBeenCalledWith(ScreeningStatus.RECOMMENDED);
  });
});
