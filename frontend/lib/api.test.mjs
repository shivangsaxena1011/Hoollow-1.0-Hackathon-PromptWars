import assert from "node:assert/strict";
import test from "node:test";

/**
 * Mirrors `getApiBaseUrl()` in `frontend/lib/api.ts` to verify Render slug,
 * full URL, and localhost fallback normalization.
 */
function resolveApiBaseUrl(rawEnv) {
  const raw = (rawEnv || "http://localhost:8000/api/v1").trim();
  if (raw.startsWith("http://") || raw.startsWith("https://")) {
    return raw.replace(/\/+$/, "");
  }
  const host = raw.replace(/\/+$/, "");
  const normalizedHost =
    !host.includes(".") && !host.startsWith("localhost") ? `${host}.onrender.com` : host;
  return `https://${normalizedHost}/api/v1`;
}

test("normalizes bare Render service slug to .onrender.com", () => {
  assert.equal(
    resolveApiBaseUrl("protocol-zero-backend-8qsg"),
    "https://protocol-zero-backend-8qsg.onrender.com/api/v1"
  );
});

test("preserves full https URL and trims trailing slash", () => {
  assert.equal(
    resolveApiBaseUrl("https://api.example.com/api/v1/"),
    "https://api.example.com/api/v1"
  );
});

test("falls back to localhost in local development", () => {
  assert.equal(resolveApiBaseUrl(""), "http://localhost:8000/api/v1");
});
