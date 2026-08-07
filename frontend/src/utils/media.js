import { API_BASE } from "../components/ExercisePage/EditExercisePage/exerciseApi.js";

/**
 * Builds a displayable image URL for a calibration pose image.
 * Appends a `?v=<timestamp>` cache-busting param so the browser always
 * fetches the freshest image after recalibration.
 * @param {string} imagePath - backend-relative image path, or falsy.
 * @returns {string} full image URL, or "" if no path was given.
 */
export const calibrationImageUrl = (imagePath) => {
  if (!imagePath) return "";

  // Backend paths may or may not have a leading slash; normalize it away
  // before prefixing with API_BASE to avoid a double slash.
  const path = imagePath.startsWith("/") ? imagePath.slice(1) : imagePath;
  return `${API_BASE}/${path}?v=${Date.now()}`;
};
