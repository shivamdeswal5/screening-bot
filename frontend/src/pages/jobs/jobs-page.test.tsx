import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import * as checkHealthHook from "@/features/health/check-health/use-check-health";
import * as listJobsHook from "@/features/jobs/list-jobs/use-list-jobs";
import { JobsPage } from "./jobs-page";

describe("JobsPage", () => {
  it("renders job templates returned from the API", () => {
    vi.spyOn(checkHealthHook, "useCheckHealthQuery").mockReturnValue({
      data: {
        status: "ok",
        postgresOk: true,
        redisOk: true,
        timestamp: "2026-12-04T10:00:00Z",
      },
      isLoading: false,
    } as ReturnType<typeof checkHealthHook.useCheckHealthQuery>);

    vi.spyOn(listJobsHook, "useListJobsQuery").mockReturnValue({
      data: [
        {
          id: "job-123",
          title: "Backend Intern (Fake Fixture)",
          mustHaveCompetencies: ["One backend language", "Git"],
          niceToHaveCompetencies: ["Node.js"],
          hasSourceExcel: true,
          sourceFilename: "sample_campus_sheet.xlsx",
          createdAt: "2026-12-04T10:00:00Z",
        },
      ],
      isLoading: false,
      isError: false,
    } as unknown as ReturnType<typeof listJobsHook.useListJobsQuery>);

    const qc = new QueryClient();
    render(
      <QueryClientProvider client={qc}>
        <MemoryRouter>
          <JobsPage />
        </MemoryRouter>
      </QueryClientProvider>
    );

    expect(screen.getByText("Backend Intern (Fake Fixture)")).toBeInTheDocument();
    expect(screen.getByText("sample_campus_sheet.xlsx")).toBeInTheDocument();
    expect(screen.getByText("Open Workbench")).toBeInTheDocument();
  });
});
