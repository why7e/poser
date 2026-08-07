import { useCallback, useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router";
import Header from "./Header.jsx";
import { BACKEND_PORT } from "../constants.jsx";
import defaultProfileIcon from "../assets/default-profile-icon.png";
import backIcon from "../assets/back-icon.png";
import warningIcon from "../assets/warning-icon.png";
import styles from "../styles/PatientExerciseDetailsPage.module.css";
import modalStyles from "../styles/Modal.module.css";
import { formatPatientName } from "../utils/patientName.js";

const apiUrl = (path) => `http://localhost:${BACKEND_PORT}${path}`;

// Format backend values for clear clinician-facing display.
function formatDate(date) {
  if (!date) return "Not provided";
  const parts = date.split("-");
  return parts.length === 3 ? `${parts[2]}/${parts[1]}/${parts[0]}` : date;
}

function formatKey(key) {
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

function exerciseDisplayName(exercise) {
  // Hide internal pose suffixes if legacy exercise data is encountered.
  const name = exercise.exercise_name || exercise.name || "Unnamed Exercise";
  return name.replace(/(?:[_\s-](?:start|target)[_\s-]?pose)$/i, "");
}

function PatientExerciseDetailsPage() {
  const { patientId } = useParams();
  const navigate = useNavigate();
  const [patient, setPatient] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [deletingExercise, setDeletingExercise] = useState("");
  const [exerciseToDelete, setExerciseToDelete] = useState(null);
  const [deleteError, setDeleteError] = useState("");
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
    loadPatient(controller.signal);
    selectPatient().catch((selectionError) => {
      console.error("Failed to select patient:", selectionError);
    });
    return () => controller.abort();
  }, [loadPatient, selectPatient]);

  const navigateForPatient = async (destination, options) => {
    try {
      await selectPatient();
      navigate(destination, options);
    } catch (selectionError) {
      setError(selectionError.message);
    }
  };

  // Delete the selected exercise and immediately update the displayed list.
  const handleDelete = async () => {
    if (!exerciseToDelete) return;

    const exercise = exerciseToDelete;
    const exerciseName = exercise.name;

    setDeletingExercise(exerciseName);
    setDeleteError("");
    try {
      const response = await fetch(
        apiUrl(
          `/patients/${encodedPatientId}/exercises/${encodeURIComponent(exerciseName)}`,
        ),
        { method: "DELETE" },
      );
      if (!response.ok) throw new Error("Unable to delete this exercise.");
      setPatient((current) => ({
        ...current,
        exercises: (current.exercises || []).filter(
          (item) => item.name !== exerciseName,
        ),
      }));
      setExerciseToDelete(null);
    } catch (requestError) {
      setDeleteError(requestError.message || "Unable to delete this exercise.");
    } finally {
      setDeletingExercise("");
    }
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
                          disabled={deletingExercise === exercise.name}
                          onClick={() => {
                            setDeleteError("");
                            setExerciseToDelete(exercise);
                          }}
                        >
                          {deletingExercise === exercise.name
                            ? "Deleting…"
                            : "Delete"}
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

      {exerciseToDelete && (
        <div
          data-testid="deleteExerciseModal"
          className={modalStyles.modalOverlay}
          onMouseDown={(event) => {
            if (event.target === event.currentTarget && !deletingExercise) {
              setExerciseToDelete(null);
            }
          }}
        >
          <div
            className={modalStyles.modal}
            role="dialog"
            aria-modal="true"
            aria-labelledby="deleteExerciseTitle"
          >
            <h2 id="deleteExerciseTitle" className={modalStyles.modalTitle}>
              Delete Exercise
            </h2>
            <p data-testid="deleteExerciseModalText" className={modalStyles.modalDescription}>
              Are you sure you want to delete{" "}
              <strong>{exerciseDisplayName(exerciseToDelete)}</strong>?
            </p>

            <div className={modalStyles.warningBox}>
              <div className={modalStyles.warningHeading}>
                <img
                  className={modalStyles.warningIcn}
                  src={warningIcon}
                  alt=""
                />
                <p>Warning</p>
              </div>
              <p className={modalStyles.warningText}>
                Deleting this exercise permanently removes its mapping,
                settings, and recorded calibration.
              </p>
            </div>

            {deleteError && (
              <p className={modalStyles.errorText} role="alert">
                {deleteError}
              </p>
            )}

            <div className={modalStyles.modalActions}>
              <button
                data-testid="deleteExerciseModalCancelButton"
                type="button"
                className={modalStyles.cancelButton}
                disabled={Boolean(deletingExercise)}
                onClick={() => setExerciseToDelete(null)}
              >
                Cancel
              </button>
              <button
                data-testid="deleteExerciseModalConfirmButton"
                type="button"
                className={modalStyles.confirmButton}
                disabled={Boolean(deletingExercise)}
                onClick={handleDelete}
              >
                {deletingExercise ? "Deleting…" : "Delete Exercise"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default PatientExerciseDetailsPage;
