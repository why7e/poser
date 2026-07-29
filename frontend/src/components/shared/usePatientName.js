import { useEffect, useState } from "react";
import { BACKEND_PORT } from "../../constants.jsx";
import { formatPatientName } from "../../utils/patientName.js";

const apiUrl = (path) => `http://localhost:${BACKEND_PORT}${path}`;

function usePatientName(patientId) {
  const [patientName, setPatientName] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    const loadPatientName = async () => {
      try {
        if (patientId) {
          const response = await fetch(
            apiUrl(`/patients/${encodeURIComponent(patientId)}`),
            { signal: controller.signal },
          );
          if (!response.ok) throw new Error("Failed to load patient");
          const patient = await response.json();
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
        if (error.name !== "AbortError") {
          console.error("Failed to load patient name:", error);
          setPatientName("");
        }
      }
    };

    loadPatientName();
    return () => controller.abort();
  }, [patientId]);

  return patientName;
}

export default usePatientName;
