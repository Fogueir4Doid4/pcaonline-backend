// O build injeta o caminho canônico e o relatório sintético versionado.
export function demoWorker(path, report) {
  const headers = { "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff" };
  const body = JSON.stringify(report);

  return {
    fetch(request) {
      if (new URL(request.url).pathname !== path) {
        return Response.json({ code: "not_found" }, { status: 404, headers });
      }
      // Política de acesso da prova: GET público sobre um único recurso sintético.
      if (request.method !== "GET") {
        return Response.json({ code: "method_not_allowed" }, {
          status: 405, headers: { ...headers, Allow: "GET" },
        });
      }
      return new Response(body, { headers: { ...headers, "Content-Type": "application/json" } });
    },
  };
}
