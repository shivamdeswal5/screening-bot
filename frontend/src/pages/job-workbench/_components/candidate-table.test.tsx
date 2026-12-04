import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { ScreeningStatus } from "@/common/screening-status.enum";
import type { CandidateResult } from "@/features/candidates/candidates.type";
import { CandidateTable } from "./candidate-table";

const SYNTHETIC_RESULTS: CandidateResult[] = [
  {
    candidateId: "cand-1",
    jobId: "job-1",
    excelRowNumber: 4,
    name: "Sample Candidate One",
    email: "sample.one@example.test",
    phone: null,
    resumeUrl: "https://drive.google.com/file/d/sample1/view",
    status: ScreeningStatus.RECOMMENDED,
    failedRule: null,
    score: 88,
    reason: "Built REST APIs with PostgreSQL",
    missingSkills: [],
    modelName: "fake-llm",
    promptVersion: "v1",
    updatedAt: "2026-12-04T10:00:00Z",
  },
  {
    candidateId: "cand-2",
    jobId: "job-1",
    excelRowNumber: 7,
    name: "Sample Candidate Two",
    email: "sample.two@example.test",
    phone: null,
    resumeUrl: "https://drive.google.com/file/d/sample2/view",
    status: ScreeningStatus.REJECTED,
    failedRule: "must_have_skills",
    score: null,
    reason: "Missing must-have competency: Git",
    missingSkills: ["Git"],
    modelName: null,
    promptVersion: null,
    updatedAt: "2026-12-04T10:01:00Z",
  },
];

describe("CandidateTable", () => {
  it("renders synthetic candidates and invokes selection callback on row click", async () => {
    const user = userEvent.setup();
    const onSelect = vi.fn();

    render(
      <CandidateTable
        results={SYNTHETIC_RESULTS}
        selectedCandidateId={null}
        onSelectCandidate={onSelect}
      />
    );

    expect(screen.getByText("Sample Candidate One")).toBeInTheDocument();
    expect(screen.getByText("88/100")).toBeInTheDocument();
    expect(screen.getByText("Git")).toBeInTheDocument();

    await user.click(screen.getByText("Sample Candidate One"));
    expect(onSelect).toHaveBeenCalledWith(SYNTHETIC_RESULTS[0]);
  });
});
