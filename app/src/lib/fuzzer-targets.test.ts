import { describe, expect, it } from "vitest";

import { listTargets, resolveTarget } from "./fuzzer-targets";

describe("fuzzer target resolution", () => {
  it("returns a successful response for a known generated path", () => {
    const result = resolveTarget(["users", "invite"], "POST");

    expect(result.status).toBe(202);
    expect(result.body.ok).toBe(true);
    expect(result.body.path).toBe("/api/users/invite");
  });

  it("returns method metadata when a path exists but the verb is unsupported", () => {
    const result = resolveTarget(["auth", "login"], "GET");

    expect(result.status).toBe(405);
    expect(result.headers.Allow).toBe("OPTIONS, POST");
    expect(result.body.ok).toBe(false);
  });

  it("returns not found for routes outside the sample target set", () => {
    const result = resolveTarget(["definitely-not-real"], "GET");

    expect(result.status).toBe(404);
    expect(result.body.ok).toBe(false);
  });

  it("lists every configured endpoint for the landing page", () => {
    expect(listTargets()).toContain("/api/files/import");
    expect(listTargets()).toContain("/api/render/status");
    expect(listTargets()).toContain("/api/admin/config");
  });
});
