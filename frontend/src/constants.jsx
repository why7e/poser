export const BACKEND_PORT = 8000;

// The packaged desktop app serves the frontend and API from the same origin.
// Vite development still needs to reach the separately running API on port 8000.
export const API_BASE_URL =
  typeof window !== "undefined" &&
  window.location.port === String(BACKEND_PORT)
    ? window.location.origin
    : `http://localhost:${BACKEND_PORT}`;

// Match app/config.py MatcherConfig defaults (new exercises use these until changed).
export const TOLERANCE_DEG = 25;
export const MIN_MATCH_RATIO = 0.8;
