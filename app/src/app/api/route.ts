import { listTargets } from "@/lib/fuzzer-targets";

export function GET(): Response {
  return Response.json({
    name: "API Griffer sample target",
    baseUrl: "https://api-fuzz.labs.nsouthern.com",
    package: "api_griffer",
    endpoints: listTargets(),
  });
}

export function OPTIONS(): Response {
  return new Response(null, {
    status: 204,
    headers: {
      Allow: "GET, OPTIONS",
    },
  });
}
