/**
 * Vercel serverless proxy: /api/* → Render backend.
 * Set BACKEND_URL on Vercel (e.g. https://flowvector-api.onrender.com).
 * Lets the frontend use same-origin /api/v1/... without baking VITE_API_URL at build time.
 */
export const config = {
  api: {
    bodyParser: false,
  },
};

function backendBase() {
  const url = process.env.BACKEND_URL || process.env.VITE_API_URL || "";
  return url.replace(/\/$/, "").replace(/\/api\/v1$/, "").replace(/\/api$/, "");
}

function readBody(req) {
  if (req.method === "GET" || req.method === "HEAD") {
    return Promise.resolve(undefined);
  }
  return new Promise((resolve, reject) => {
    const chunks = [];
    req.on("data", (chunk) => chunks.push(chunk));
    req.on("end", () => resolve(chunks.length ? Buffer.concat(chunks) : undefined));
    req.on("error", reject);
  });
}

export default async function handler(req, res) {
  const backend = backendBase();
  if (!backend) {
    res.status(503).json({
      detail:
        "BACKEND_URL is not set on Vercel. Add your Render API URL (e.g. https://flowvector-api.onrender.com).",
    });
    return;
  }

  const segments = req.query.path;
  const pathPart = Array.isArray(segments) ? segments.join("/") : segments || "";
  const qs = req.url?.includes("?") ? req.url.slice(req.url.indexOf("?")) : "";
  const target = `${backend}/api/${pathPart}${qs}`;

  const headers = {};
  for (const [key, value] of Object.entries(req.headers)) {
    if (!value || key === "host") continue;
    headers[key] = Array.isArray(value) ? value.join(", ") : value;
  }

  const body = await readBody(req);
  const upstream = await fetch(target, {
    method: req.method,
    headers,
    body,
  });

  res.status(upstream.status);
  upstream.headers.forEach((value, key) => {
    if (key.toLowerCase() === "transfer-encoding") return;
    res.setHeader(key, value);
  });

  const buffer = Buffer.from(await upstream.arrayBuffer());
  res.send(buffer);
}
