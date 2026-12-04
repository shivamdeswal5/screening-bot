import { AxiosError, AxiosHeaders } from "axios";
import { describe, expect, it } from "vitest";
import { formatShortHash } from "@/common/format-date";
import { extractApiError } from "@/config/axios";

describe("extractApiError", () => {
  it("extracts string detail from FastAPI HTTPException responses", () => {
    const err = new AxiosError("Request failed", "ERR_BAD_REQUEST", undefined, undefined, {
      status: 404,
      statusText: "Not Found",
      headers: new AxiosHeaders(),
      config: { headers: new AxiosHeaders() },
      data: { detail: "Job not found" },
    });
    expect(extractApiError(err)).toEqual({
      message: "Job not found",
      status: 404,
    });
  });

  it("joins FastAPI validation error detail arrays", () => {
    const err = new AxiosError("Unprocessable Entity", "ERR_BAD_REQUEST", undefined, undefined, {
      status: 422,
      statusText: "Unprocessable Entity",
      headers: new AxiosHeaders(),
      config: { headers: new AxiosHeaders() },
      data: {
        detail: [{ msg: "Field required" }, { msg: "String should have at least 1 character" }],
      },
    });
    expect(extractApiError(err)).toEqual({
      message: "Field required; String should have at least 1 character",
      status: 422,
    });
  });
});

describe("formatShortHash", () => {
  it("shortens long SHA-256 layout signatures cleanly", () => {
    expect(formatShortHash("0123456789abcdef0123456789abcdef")).toBe("012345…cdef");
  });
});
