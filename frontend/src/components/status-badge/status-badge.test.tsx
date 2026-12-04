import { render, screen } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ScreeningStatus } from "@/common/screening-status.enum";
import { StatusBadge } from "./status-badge";

describe("StatusBadge", () => {
  it("renders human-readable labels for all screening outcomes and pending", () => {
    const { rerender } = render(<StatusBadge status={ScreeningStatus.RECOMMENDED} />);
    expect(screen.getByText("Recommended")).toBeInTheDocument();

    rerender(<StatusBadge status={ScreeningStatus.NEEDS_REVIEW} />);
    expect(screen.getByText("Needs review")).toBeInTheDocument();

    rerender(<StatusBadge status={ScreeningStatus.REJECTED} />);
    expect(screen.getByText("Rejected")).toBeInTheDocument();

    rerender(<StatusBadge status={null} />);
    expect(screen.getByText("Pending")).toBeInTheDocument();
  });
});
