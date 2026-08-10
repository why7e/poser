import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router";
import Header from "./Header.jsx";
import { BACKEND_PORT } from "../constants.jsx";
import defaultProfileIcon from "../public/default-profile-icon.png";
import backIcon from "../public/back-icon.png";
import styles from "../styles/PatientExerciseDetailsPage.module.css";
import { formatPatientName } from "../utils/patientName.js";
import ConfirmDeleteModal from "../shared/ConfirmDeleteModal.jsx";

const apiUrl = (path) => `http://localhost:${BACKEND_PORT}${path}`;

/**
 * Function formats a backend "YYYY-MM-DD" date string as "DD/MM/YYYY" for
 * clinician-facing display
 * @param {string} date - ISO date string, or not provided
 * @returns {string} formatted date, or "Not provided" if empty
 */
const formatDate = (date) => {
  if (!date) return "Not provided";
  const parts = date.split("-");
  return parts.length === 3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : date;
}

/**
 * Function formats a raw key binding into a readable display label
 * (e.g. "up" -> "UP ARROW")
 * @param {string} key - raw key value stored on the exercise
 * @returns {string} display-ready key label, or "NOT ASSIGNED" if empty
 */
const formatKey = (key) => {
  if (!key) return "NOT ASSIGNED";

  const aliases = {
    up: "UP ARROW",
    down: "DOWN ARROW",
    left: "LEFT ARROW",
    right: "RIGHT ARROW",
    space: "SPACE",
    enter: "ENTER",
    esc: "ESCAPE",
  };
  const strippedKey = String(key).replace(/^Key\./i, "");
  return (aliases[strippedKey.toLowerCase()] || strippedKey)
    .replaceAll("_", " ")
    .toUpperCase();
}

/**
 * Function creates a clinician-facing exercise name, stripping any internal
 * start/target-pose suffix that may appear on legacy exercise records.
 * @param {object} exercise - exercise record with `exercise_name` or `name`.
 * @returns {string} display-ready exercise name.
 */
const exerciseDisplayName = (exercise) => {
  // Hide internal pose suffixes if legacy exercise data is encountered.
  const name = exercise.exercise_name || exercise.name || "Unnamed Exercise";
  return name.replace(/(?:[_\s-](?:start|target)[_\s-]?pose)$/i, "");
}

/**
 * PatientExerciseDetailsPage: displays a read-only view of a patient's profile
 * and their exercise mappings, with actions to add, edit, delete exercises, or
 * launch a session for this patient
 * Reads `:patientId` from the route
 */
function PatientExerciseDetailsPage() {
  const { patientId } = useParams();
  const navigate = useNavigate();
  const [patient, setPatient] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [exerciseToDelete, setExerciseToDelete] = useState(null);
  const encodedPatientId = encodeURIComponent(patientId || "");

  // Keep the backend's active patient aligned with the displayed profile.
  const selectPatient = useCallback(async () => {
    const response = await fetch(
      apiUrl(`/patients/${encodedPatientId}/select`),
      { method: "POST" },
    );
    if (!response.ok) throw new Error("Unable to select this patient.");
  }, [encodedPatientId]);

  // Load the patient details and exercise mappings for this route.
  const loadPatient = useCallback(
    async (signal) => {
      if (!patientId) return;

      setLoading(true);
      setError("");
      try {
        const response = await fetch(apiUrl(`/patients/${encodedPatientId}`), {
          signal,
        });
        if (!response.ok) {
          throw new Error(
            response.status === 404
              ? "Patient not found."
              : "Unable to load patient details.",
          );
        }
        setPatient(await response.json());
      } catch (requestError) {
        if (requestError.name !== "AbortError") {
          setError(requestError.message || "Unable to load patient details.");
        }
      } finally {
        if (!signal?.aborted) setLoading(false);
      }
    },
    [encodedPatientId, patientId],
  );

  useEffect(() => {
    const controller = new AbortController();

    // place setState in wrapper to avoid early call 
    queueMicrotask(() => {
      loadPatient(controller.signal);
    });

    selectPatient().catch((selectionError) => {
      console.error("Failed to select patient:", selectionError);
    });

    return () => controller.abort();
  }, [loadPatient, selectPatient]);

  /**
   * Function ensures the backend has this patient selected before navigating so
   * the destination page (session/exercise pages) operates on the right
   * patient's data
   * @param {string} destination - route path to navigate to
   * @param {object} [options] - react-router navigate options
   */
  const navigateForPatient = async (destination, options) => {
    try {
      await selectPatient();
      navigate(destination, options);
    } catch (selectionError) {
      setError(selectionError.message);
    }
  };

  // Delete the selected exercise and immediately update the displayed list.
  const handleDelete = async (exercise) => {
    const response = await fetch(
      apiUrl(
        `/patients/${encodedPatientId}/exercises/${encodeURIComponent(exercise.name)}`,
      ),
      { method: "DELETE" },
    );
    if (!response.ok) throw new Error("Unable to delete this exercise.");
    setPatient((current) => ({
      ...current,
      exercises: (current.exercises || []).filter(
        (item) => item.name !== exercise.name,
      ),
    }));
    setExerciseToDelete(null);
  };

  const fullName = patient
    ? `${patient.first_name} ${patient.last_name}`.trim()
    : "Patient";
  const displayName = patient
    ? formatPatientName(patient.first_name, patient.last_name)
    : fullName;
  const exercises = patient?.exercises || [];

  return (
    <div className={styles.page}>
      <Header variant="blue">
        {/* Show patient's name and launch session button in header */}
        <div className={styles.headerControls}>
          <h1
            data-testid="patientDetailContextTitle"
            className={styles.headerPatientName}
            title={fullName}
          >
            {displayName}
          </h1>
          <button
            type="button"
            className={styles.launchButton}
            disabled={!patient}
            onClick={() =>
              navigateForPatient(
                `/session?patient=${encodeURIComponent(patientId)}`,
              )
            }
          >
            Launch Session
          </button>
        </div>
      </Header>

      <main className={styles.main}>
        {loading && <p className={styles.statusMessage}>Loading patient…</p>}

        {!loading && error && !patient && (
          <div className={styles.errorState} role="alert">
            <p>{error}</p>
            <button type="button" onClick={() => loadPatient()}>
              Try Again
            </button>
          </div>
        )}

        {patient && (
          <>
            {/* Show the patient's read-only profile information. */}
            <section className={styles.patientSection}>
              <div className={styles.photoContainer}>
                <img
                  data-testid="patientProfilePhoto"
                  className={
                    patient.photo ? styles.patientPhoto : styles.placeholderIcon
                  }
                  src={patient.photo || defaultProfileIcon}
                  alt={
                    patient.photo
                      ? `${fullName}'s profile`
                      : "Default patient profile"
                  }
                />
              </div>

              <div className={styles.detailsPanel}>
                <h2 className={styles.sectionTitle}>Patient Details</h2>
                <dl
                  className={styles.detailsList}
                  aria-label="Read-only patient details"
                >
                  <div className={styles.detailField}>
                    <dt>First name</dt>
                    <dd data-testid="patientDetailsFirstName">
                      {patient.first_name || "Not provided"}
                    </dd>
                  </div>
                  <div className={styles.detailField}>
                    <dt>Last name</dt>
                    <dd data-testid="patientDetailsLastName">
                      {patient.last_name || "Not provided"}
                    </dd>
                  </div>
                  <div className={styles.detailField}>
                    <dt>Gender</dt>
                    <dd data-testid="patientDetailsGender">
                      {patient.gender || "Not provided"}
                    </dd>
                  </div>
                  <div className={styles.detailField}>
                    <dt>Date of birth</dt>
                    <dd data-testid="patientDetailsBirthdate">
                      {formatDate(patient.date_of_birth)}
                    </dd>
                  </div>
                  <div className={styles.detailField}>
                    <dt>Rehabilitation type</dt>
                    <dd data-testid="patientDetailsRehabType">
                      {patient.rehabilitation_type || "Not provided"}
                    </dd>
                  </div>
                  <div className={styles.detailField}>
                    <dt>Medical record number</dt>
                    <dd data-testid="patientDetailsMRN">
                      {patient.mrn || "Not provided"}
                    </dd>
                  </div>
                </dl>
              </div>
            </section>

            {/* Show the exercises currently assigned to this patient. */}
            <section className={styles.exerciseSection}>
              <div className={styles.exerciseHeader}>
                <h2 className={styles.exerciseTitle}>Exercise Mapping</h2>
                <button
                  data-testid="addNewExerciseButton"
                  type="button"
                  className={styles.addExerciseButton}
                  onClick={() =>
                    navigateForPatient(
                      `/patient/${encodedPatientId}/exercises/new`,
                    )
                  }
                >
                  Add New Exercise
                </button>
              </div>

              {error && (
                <p className={styles.inlineError} role="alert">
                  {error}
                </p>
              )}

              {exercises.length === 0 ? (
                <div className={styles.emptyState}>
                  <p>No exercises have been assigned to this patient yet.</p>
                </div>
              ) : (
                // Show all exercise mappings of the patient 
                <div className={styles.exerciseGrid}>
                  {exercises.map((exercise) => (
                    <article
                      data-testid={`exerciseCard-${exercise.name}`}
                      className={styles.exerciseCard}
                      key={exercise.name}
                    >
                      <h3
                        data-testid={`exerciseName-${exercise.name}`}
                        className={styles.exerciseName}
                      >
                        {exerciseDisplayName(exercise)}
                      </h3>
                      <p
                        data-testid={`exerciseKey-${exercise.name}`}
                        className={styles.exerciseKey}
                      >
                        Key: {formatKey(exercise.keystroke)}
                      </p>
                      {/* Each card has edit and delete mapping action buttons */}
                      <div className={styles.cardActions}>
                        <button
                          data-testid={`editExerciseButton-${exercise.name}`}
                          type="button"
                          className={styles.editButton}
                          aria-label={`Edit ${exerciseDisplayName(exercise)}`}
                          onClick={() =>
                            navigateForPatient(
                              `/editExercise?exercise=${encodeURIComponent(exercise.name)}`,
                              {
                                state: {
                                  from: `/patient/${encodedPatientId}`,
                                },
                              },
                            )
                          }
                        >
                          Edit
                        </button>
                        <button
                          data-testid={`deleteExerciseButton-${exercise.name}`}
                          type="button"
                          className={styles.deleteButton}
                          onClick={() => {
                            setExerciseToDelete(exercise);
                          }}
                        >
                          Delete
                        </button>
                      </div>
                    </article>
                  ))}
                </div>
              )}
            </section>
          </>
        )}

        <button
          type="button"
          className={styles.backButton}
          onClick={() => navigate("/dashboard")}
          aria-label="Back to patient dashboard"
        >
          <img src={backIcon} alt="" />
        </button>
      </main>
      
      {/* Confirmation pop up for deleting a patient's exercise mapping */}
      {exerciseToDelete && (
        <ConfirmDeleteModal
          title="Delete Exercise"
          itemName={exerciseDisplayName(exerciseToDelete)}
          warningText={
            `Deleting this exercise permanently removes its mapping, settings, 
            and recorded calibration.`
          }
          confirmLabel="Delete Exercise"
          onClose={() => setExerciseToDelete(null)}
          onDelete={() => handleDelete(exerciseToDelete)}
        />
      )}
    </div>
  );
}

export default PatientExerciseDetailsPage;
