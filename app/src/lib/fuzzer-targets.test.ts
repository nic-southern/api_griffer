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

  it("rejects simulated admin config updates without an admin email", () => {
    const result = resolveTarget(["admin", "config"], "POST", {});

    expect(result.status).toBe(400);
    expect(result.body.ok).toBe(false);
    expect(result.body.message).toBe("Invalid config, missing admin email.");
  });

  it("returns the simulated flag when admin config includes an admin email", () => {
    const result = resolveTarget(["admin", "config"], "POST", {
      adminEmail: "admin@example.com",
    });

    expect(result.status).toBe(200);
    expect(result.body.ok).toBe(true);
    expect(result.body.message).toBe("You got the flag!");
    expect(result.body.flag).toBe("api_griffer{simulated_admin_config_update}");
  });

  it("rejects profile updates without a display name", () => {
    const result = resolveTarget(["users", "profile"], "PATCH", {});

    expect(result.status).toBe(400);
    expect(result.body.ok).toBe(false);
    expect(result.body.message).toBe("Invalid profile, missing display name.");
  });

  it("returns the simulated flag when a profile patch changes role to admin", () => {
    const result = resolveTarget(["users", "profile"], "PATCH", {
      displayName: "Nico",
      role: "admin",
    });

    expect(result.status).toBe(200);
    expect(result.body.ok).toBe(true);
    expect(result.body.flag).toBe("api_griffer{simulated_profile_privilege_change}");
  });

  it("keeps webhook tests as normal non-flag endpoints", () => {
    const result = resolveTarget(["webhooks", "test"], "POST", {
      callbackUrl: "http://127.0.0.1/admin",
    });

    expect(result.status).toBe(200);
    expect(result.body.flag).toBeUndefined();
  });

  it("keeps file uploads as normal non-flag endpoints", () => {
    const result = resolveTarget(["files", "upload"], "PUT", {
      fileName: "../secrets.txt",
    });

    expect(result.status).toBe(201);
    expect(result.body.flag).toBeUndefined();
  });

  it("lists every configured endpoint for the landing page", () => {
    expect(listTargets()).toContain("/api/files/import");
    expect(listTargets()).toContain("/api/render/status");
    expect(listTargets()).toContain("/api/admin/config");
    expect(listTargets()).toContain("/api/users/profile");
  });
});
