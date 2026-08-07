import { BACKEND_PORT } from "../../../constants.jsx";

// Shared by every page that talks to the backend (Add/Edit exercise,
// landmarks lookup, session launch, etc.) so the base URL lives in one place.
export const API_BASE = `http://localhost:${BACKEND_PORT}`;

/**
 * Parses a fetch Response as JSON and throws a readable error if the
 * request failed, so every call site can just `await` and `try/catch`.
 * @param {Response} response
 * @param {string} fallbackMessage - used if the backend didn't send a detail/error.
 */
const parseJsonOrThrow = async (response, fallbackMessage) => {
  const data = await response.json().catch(() => ({}));
  if (!response.ok) {
    throw new Error(data.detail || data.error || fallbackMessage);
  }
  return data;
};

// Loads the full list of trackable joints/landmarks.
export const fetchLandmarks = async () => {
  const response = await fetch(`${API_BASE}/landmarks`);
  const data = await parseJsonOrThrow(response, "Failed to load joints.");
  return data.landmarks ?? [];
};

// Loads the list of saved exercises (name + summary fields only)
export const fetchExercises = async () => {
  const response = await fetch(`${API_BASE}/exercises`);
  const data = await parseJsonOrThrow(response, "Failed to load exercises.");
  return data.exercises ?? [];
};

// Loads full details for a single exercise by name
export const fetchExercise = async (name) => {
  const response = await fetch(
    `${API_BASE}/exercises/${encodeURIComponent(name)}`,
  );
  return parseJsonOrThrow(response, "Could not load exercise.");
};

// Returns whether an exercise with this name already exists
export const checkExerciseNameExists = async (name) => {
  const response = await fetch(
    `${API_BASE}/exercises/exists?name=${encodeURIComponent(name)}`,
  );
  const data = await parseJsonOrThrow(response, "Could not check exercise name.");
  return Boolean(data.exists);
};

// Partially updates an existing exercise (rename, thresholds, joints, etc.)
export const patchExercise = async (name, payload) => {
  const response = await fetch(
    `${API_BASE}/exercises/${encodeURIComponent(name)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    },
  );
  return parseJsonOrThrow(response, "Update failed.");
};

// Creates (or, with `overwrite: true` in the payload, recreates) an exercise draft
export const createExercise = async (payload) => {
  const response = await fetch(`${API_BASE}/exercises`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJsonOrThrow(response, "Could not create exercise.");
};
