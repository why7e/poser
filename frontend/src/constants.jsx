const DEFAULT_BACKEND_PORT = 8000;

export const BACKEND_URL = import.meta.env.DEV
  ? `http://127.0.0.1:${import.meta.env.VITE_BACKEND_PORT ?? DEFAULT_BACKEND_PORT}`
  : window.location.origin;

export const TOLERANCE_DEGREE = 20;
export const MIN_MATCH_RATIO = 0.85;
