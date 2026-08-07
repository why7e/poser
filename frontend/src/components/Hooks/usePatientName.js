import { useEffect, useState } from "react";
import { BACKEND_PORT } from "../../constants.jsx";
import { formatPatientName } from "../../utils/patientName.js";

/**
 * Function builds a backend API URL for the supplied endpoint.
 *
 * @param {string} path - API endpoint path.
 * @returns {string} Fully qualified API URL.
 */
const apiUrl = (path) => `http://localhost:${BACKEND_PORT}${path}`;

/**
 * usePatientName: retrieves and formats the currently selected patient's name
 *  - If a patient ID is provided, that patient is fetched directly
 *  - Otherwise, the hook falls back to the legacy endpoint which returns
 *    all patients and the currently selected patient ID
 *
 * The returned name is formatted for compact display using
 * `formatPatientName()`
 *
 * @param {string | number} patientId - Optional patient identifier
 * @returns {string} Formatted patient name
 */
function usePatientName(patientId) {
  const [patientName, setPatientName] = useState("");

  useEffect(() => {
    // Allow in-flight requests to be cancelled when the component unmounts
    // or when the patient ID changes
    const controller = new AbortController();

    // Function fetches the patient record and updates the displayed name
    const loadPatientName = async () => {
      try {
        if (patientId) {
          // Fetch a specific patient when an ID is available
          const response = await fetch(
            apiUrl(`/patients/${encodeURIComponent(patientId)}`),
            { signal: controller.signal },
          );
          if (!response.ok) throw new Error("Failed to load patient");
          const patient = await response.json();
          // Prefer the formatted first/last name, falling back to the
          // backend-provided full name if necessary
          setPatientName(
            formatPatientName(patient.first_name, patient.last_name) ||
              patient.full_name ||
              "",
          );
          return;
        }

        // Legacy routes without an ID use the backend's selected patient.
        const response = await fetch(apiUrl("/patients"), {
          signal: controller.signal,
        });
        if (!response.ok) throw new Error("Failed to load patients");
        const data = await response.json();
        // Find the patient matching the backend's selected patient ID
        const patient = (data.patients || []).find(
          (item) => item.patient_id === data.selected_patient_id,
        );
        setPatientName(
          patient
            ? formatPatientName(patient.first_name, patient.last_name) ||
                patient.full_name ||
                ""
            : "",
        );
      } catch (error) {
        // Ignore cancellation errors, but log request failures
        if (error.name !== "AbortError") {
          console.error("Failed to load patient name:", error);
          setPatientName("");
        }
      }
    };

    loadPatientName();
    // Cancel any outstanding request during cleanup
    return () => controller.abort();
  }, [patientId]);

  return patientName;
}

export default usePatientName;
