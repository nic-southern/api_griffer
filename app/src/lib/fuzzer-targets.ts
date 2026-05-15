type HttpMethod = "GET" | "POST" | "PUT" | "PATCH" | "DELETE" | "OPTIONS";

type TargetDefinition = {
  readonly segments: readonly string[];
  readonly methods: readonly Exclude<HttpMethod, "OPTIONS">[];
  readonly status: number;
  readonly summary: string;
};

type TargetBody = {
  ok: boolean;
  package: "api_griffer";
  path: string;
  method: string;
  message: string;
  flag?: string;
  availableEndpoints?: string[];
  allowedMethods?: string[];
};

export type TargetResult = {
  status: number;
  headers: Record<string, string>;
  body: TargetBody;
};

const TARGETS: readonly TargetDefinition[] = [
  { segments: ["health"], methods: ["GET"], status: 200, summary: "Health check" },
  { segments: ["status"], methods: ["GET"], status: 200, summary: "Service status" },
  { segments: ["version"], methods: ["GET"], status: 200, summary: "Version metadata" },
  { segments: ["auth", "login"], methods: ["POST"], status: 200, summary: "Start a session" },
  { segments: ["auth", "logout"], methods: ["POST"], status: 204, summary: "End a session" },
  { segments: ["auth", "token"], methods: ["POST"], status: 201, summary: "Issue a token" },
  { segments: ["auth", "refresh-token"], methods: ["POST"], status: 200, summary: "Refresh a token" },
  { segments: ["users"], methods: ["GET", "POST"], status: 200, summary: "User collection" },
  { segments: ["users", "invite"], methods: ["POST"], status: 202, summary: "Invite a user" },
  { segments: ["users", "list"], methods: ["GET"], status: 200, summary: "List users" },
  { segments: ["users", "profile"], methods: ["GET", "PATCH"], status: 200, summary: "User profile" },
  { segments: ["users", "reset"], methods: ["POST"], status: 202, summary: "Reset a user" },
  { segments: ["files", "upload"], methods: ["POST", "PUT"], status: 201, summary: "Upload a file" },
  { segments: ["files", "import"], methods: ["POST"], status: 202, summary: "Import a file" },
  { segments: ["files", "download"], methods: ["GET"], status: 200, summary: "Download a file" },
  { segments: ["render", "status"], methods: ["GET"], status: 200, summary: "Render status" },
  { segments: ["render", "preview"], methods: ["POST"], status: 200, summary: "Create a preview" },
  { segments: ["admin", "config"], methods: ["GET", "POST", "PATCH"], status: 200, summary: "Admin config" },
  { segments: ["reports", "export"], methods: ["POST"], status: 202, summary: "Export a report" },
  { segments: ["webhooks", "test"], methods: ["POST"], status: 200, summary: "Test a webhook" },
  { segments: ["search", "query"], methods: ["GET", "POST"], status: 200, summary: "Search records" },
  { segments: ["projects", "list"], methods: ["GET"], status: 200, summary: "List projects" },
  { segments: ["tokens", "refresh"], methods: ["POST"], status: 200, summary: "Refresh tokens" },
];

const JSON_HEADERS = {
  "Content-Type": "application/json",
  "Cache-Control": "no-store",
};

export function listTargets(): string[] {
  return TARGETS.map((target) => toApiPath(target.segments));
}

export function resolveTarget(
  segments: readonly string[],
  method: string,
  payload?: unknown,
): TargetResult {
  const normalizedMethod = method.toUpperCase();
  const cleanSegments = segments.map((segment) => segment.trim()).filter(Boolean);
  const path = toApiPath(cleanSegments);
  const target = TARGETS.find((candidate) => samePath(candidate.segments, cleanSegments));

  if (!target) {
    return {
      status: 404,
      headers: JSON_HEADERS,
      body: {
        ok: false,
        package: "api_griffer",
        path,
        method: normalizedMethod,
        message: "No sample endpoint matched this path.",
        availableEndpoints: listTargets(),
      },
    };
  }

  const allowedMethods = ["OPTIONS", ...target.methods].sort();

  if (normalizedMethod === "OPTIONS") {
    return {
      status: 204,
      headers: {
        ...JSON_HEADERS,
        Allow: allowedMethods.join(", "),
      },
      body: {
        ok: true,
        package: "api_griffer",
        path,
        method: normalizedMethod,
        message: "Endpoint options are available.",
        allowedMethods,
      },
    };
  }

  if (!target.methods.includes(normalizedMethod as Exclude<HttpMethod, "OPTIONS">)) {
    return {
      status: 405,
      headers: {
        ...JSON_HEADERS,
        Allow: allowedMethods.join(", "),
      },
      body: {
        ok: false,
        package: "api_griffer",
        path,
        method: normalizedMethod,
        message: "This endpoint exists, but not for this method.",
        allowedMethods,
      },
    };
  }

  if (samePath(target.segments, ["admin", "config"]) && normalizedMethod === "POST") {
    return resolveAdminConfigPost(cleanSegments, normalizedMethod, allowedMethods, payload);
  }

  if (samePath(target.segments, ["users", "profile"]) && normalizedMethod === "PATCH") {
    return resolveUsersProfilePatch(cleanSegments, normalizedMethod, allowedMethods, payload);
  }

  return {
    status: target.status,
    headers: JSON_HEADERS,
    body: {
      ok: true,
      package: "api_griffer",
      path,
      method: normalizedMethod,
      message: target.summary,
      allowedMethods,
    },
  };
}

function resolveAdminConfigPost(
  segments: readonly string[],
  method: string,
  allowedMethods: string[],
  payload: unknown,
): TargetResult {
  const adminEmail = readAdminEmail(payload);

  if (!adminEmail) {
    return {
      status: 400,
      headers: JSON_HEADERS,
      body: {
        ok: false,
        package: "api_griffer",
        path: toApiPath(segments),
        method,
        message: "Invalid config, missing admin email.",
        allowedMethods,
      },
    };
  }

  return {
    status: 200,
    headers: JSON_HEADERS,
    body: {
      ok: true,
      package: "api_griffer",
      path: toApiPath(segments),
      method,
      message: "You got the flag!",
      flag: "api_griffer{simulated_admin_config_update}",
      allowedMethods,
    },
  };
}

function resolveUsersProfilePatch(
  segments: readonly string[],
  method: string,
  allowedMethods: string[],
  payload: unknown,
): TargetResult {
  const displayName = readStringField(payload, ["displayName", "display_name", "name"]);
  const role = readStringField(payload, ["role"]);

  if (!displayName) {
    return validationError(segments, method, allowedMethods, "Invalid profile, missing display name.");
  }

  if (role === "admin") {
    return flagResult(
      segments,
      method,
      allowedMethods,
      "You got the flag!",
      "api_griffer{simulated_profile_privilege_change}",
    );
  }

  return {
    status: 200,
    headers: JSON_HEADERS,
    body: {
      ok: true,
      package: "api_griffer",
      path: toApiPath(segments),
      method,
      message: "Profile updated.",
      allowedMethods,
    },
  };
}

function readAdminEmail(payload: unknown): string | undefined {
  if (!payload || typeof payload !== "object") {
    return undefined;
  }

  const record = payload as Record<string, unknown>;
  const value = record.adminEmail ?? record.admin_email ?? record.email;

  return typeof value === "string" && value.includes("@") ? value : undefined;
}

function readStringField(payload: unknown, names: readonly string[]): string | undefined {
  if (!payload || typeof payload !== "object") {
    return undefined;
  }

  const record = payload as Record<string, unknown>;

  for (const name of names) {
    const value = record[name];

    if (typeof value === "string" && value.trim()) {
      return value.trim();
    }
  }

  return undefined;
}

function validationError(
  segments: readonly string[],
  method: string,
  allowedMethods: string[],
  message: string,
): TargetResult {
  return {
    status: 400,
    headers: JSON_HEADERS,
    body: {
      ok: false,
      package: "api_griffer",
      path: toApiPath(segments),
      method,
      message,
      allowedMethods,
    },
  };
}

function flagResult(
  segments: readonly string[],
  method: string,
  allowedMethods: string[],
  message: string,
  flag: string,
): TargetResult {
  return {
    status: 200,
    headers: JSON_HEADERS,
    body: {
      ok: true,
      package: "api_griffer",
      path: toApiPath(segments),
      method,
      message,
      flag,
      allowedMethods,
    },
  };
}

function samePath(left: readonly string[], right: readonly string[]): boolean {
  return left.length === right.length && left.every((part, index) => part === right[index]);
}

function toApiPath(segments: readonly string[]): string {
  return `/api/${segments.join("/")}`;
}
