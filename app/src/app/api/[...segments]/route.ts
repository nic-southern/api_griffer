import { resolveTarget } from "@/lib/fuzzer-targets";

type RouteContext = {
  params: Promise<{
    segments: string[];
  }>;
};

async function handleRequest(request: Request, context: RouteContext): Promise<Response> {
  const { segments } = await context.params;
  const result = resolveTarget(segments, request.method);

  if (result.status === 204) {
    return new Response(null, {
      status: result.status,
      headers: result.headers,
    });
  }

  return Response.json(result.body, {
    status: result.status,
    headers: result.headers,
  });
}

export const GET = handleRequest;
export const POST = handleRequest;
export const PUT = handleRequest;
export const PATCH = handleRequest;
export const DELETE = handleRequest;
export const OPTIONS = handleRequest;
