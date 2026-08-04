import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { BACKEND_PORT } from "../constants.jsx";
import usePatientName from "./shared/usePatientName.js";

import styles from "../styles/LaunchSessionPage.module.css";
import modalStyles from "../styles/Modal.module.css";
import Header from "./Header.jsx";
import VideoStream from "./VideoStream.jsx";
import activeIcon from "../assets/active-icon.png";
import inactiveIcon from "../assets/inactive-icon.png";
import backIcon from "../assets/back-icon.png";

/**
 * LaunchSessionPage: main session control screen and lets the clincian
 *  - preview the camera feed,
 *  - enable/disable exercises for the current patient,
 *  - start/end a pose-matching session,
 *  - and download the resulting session report
 * Reads the selected patient from the `patient` query param, if present
 */
function LaunchSessionPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const patientId = searchParams.get("patient");
  const patientName = usePatientName(patientId);

  const [started, setStarted] = useState(false);
  const [isFullScreen, setIsFullScreen] = useState(false);

  // List of exercises loaded from the backend
  const [exercises, setExercises] = useState([]);
  const [loadingExercises, setLoadingExercises] = useState(true);
  const [exerciseError, setExerciseError] = useState("");

  const [matchedExercise, setMatchedExercise] = useState(null);

  // A session must never outlive this page: leaving it should immediately
  // release held keys and reset the pose sequencer on the backend.
  useEffect(() => {
    return () => {
      fetch(`http://localhost:${BACKEND_PORT}/session/end`, {
        method: "POST",
        keepalive: true,
      }).catch((err) => console.error("Failed to end session on exit:", err));
    };
  }, []);

  // While a session is active, poll the backend every 500ms for the
  // currently matched exercise pose, so the sidebar can highlight it live.
  useEffect(() => {
    if (!started) {
      return;
    }

    let isActive = true;

    const poll = async () => {
      try {
        const res = await fetch(`http://localhost:${BACKEND_PORT}/match`);
        if (!res.ok) throw new Error("Failed to fetch match status");
        const data = await res.json();
        if (isActive) {
          setMatchedExercise(data.matched ? data.exercise_name : null);
        }
      } catch (err) {
        console.error("Match polling failed:", err);
      }
    };

    poll();
    const intervalId = setInterval(poll, 500);

    return () => {
      isActive = false;
      clearInterval(intervalId);
      setMatchedExercise(null);
    };
  }, [started]);

  // Retrieve the previously saved exercises from backend on page load
  useEffect(() => {
    const loadExercises = async () => {
      setLoadingExercises(true);
      setExerciseError("");
      try {
        if (patientId) {
          const selectResponse = await fetch(
            `http://localhost:${BACKEND_PORT}/patients/${encodeURIComponent(patientId)}/select`,
            { method: "POST" },
          );
          if (!selectResponse.ok) throw new Error("Failed to select patient");
        }
        const res = await fetch(`http://localhost:${BACKEND_PORT}/exercises`);
        if (!res.ok) throw new Error("Failed to load exercises");
        const data = await res.json();
        setExercises(
          (data.exercises || []).map((exercise) => ({
            name: exercise.name,
            keystroke: exercise.keystroke,
            enabled: exercise.enabled,
            startPose: exercise.start_pose,
            targetPose: exercise.target_pose,
          })),
        );
      } catch (err) {
        console.error("Failed to load exercise list:", err);
        setExerciseError(err.message || "Failed to load exercises");
      } finally {
        setLoadingExercises(false);
      }
    };
    loadExercises();
  }, [patientId]);

  /**
   * Function toggles whether an exercise is active during the session
   *  - Updates local state immediately for a responsive UI
   *  - then syncs the change to the backend in the background.
   * @param {string} name - the exercise's unique name/identifier.
   */
  const toggleExercise = (name) => {
    // Update the interface immediately
    setExercises((currentExercises) =>
      currentExercises.map((exercise) =>
        exercise.name === name
          ? {
            ...exercise,
            enabled: !exercise.enabled,
          }
          : exercise,
      ),
    );
    fetch(
      `http://localhost:${BACKEND_PORT}/exercises/${encodeURIComponent(name)}/toggle`,
      { method: "POST" },
    ).catch((err) => console.error("Failed to toggle exercise:", err));
  };

  const [isDownloading, setIsDownloading] = useState(false);
  const [sessionSummary, setSessionSummary] = useState(null);
  const [showSummaryModal, setShowSummaryModal] = useState(false);

  /**
   * Function starts a new session if one isn't running, or ends the current
   * session if one is. On end session, function stores the returned stats and 
   * opens the summary modal.
   */
  const handleSessionToggle = async () => {
    try {
      if (!started) {
        const response = await fetch(
          `http://localhost:${BACKEND_PORT}/session/start`,
          {
            method: "POST",
            ...(patientId
              ? {
                headers: { "Content-Type": "application/json" },
                body: JSON.stringify({ patient_id: patientId }),
              }
              : {}),
          },
        );
        if (!response.ok) {
          throw new Error("Failed to start session");
        }
        setSessionSummary(null);
        setShowSummaryModal(false);
        setStarted(true);
        return;
      }
      const response = await fetch(
        `http://localhost:${BACKEND_PORT}/session/end`,
        {
          method: "POST",
        },
      );
      if (!response.ok) {
        throw new Error("Failed to end session");
      }
      const data = await response.json();

      setStarted(false);
      setMatchedExercise(null);
      setSessionSummary(data.stats);
      setShowSummaryModal(true);
    } catch (err) {
      console.error("Failed to update session state:", err);
      alert(err.message || "Failed to update session.");
    }
  };

  /**
   * Function downloads the most recent session's report as a file. The report 
   * is only available once a session has ended. Function also guards against 
   * duplicate downloads while one is already in flight.
   */
  async function downloadSessionReport() {
    if (started || isDownloading) return;

    setIsDownloading(true);

    try {
      const response = await fetch(
        `http://localhost:${BACKEND_PORT}/session/stats/download`,
      );

      if (!response.ok) {
        throw new Error("Failed to download session report.");
      }

      const blob = await response.blob();
      const url = URL.createObjectURL(blob);

      const disposition = response.headers.get("Content-Disposition");
      const filename =
        disposition?.match(/filename="?([^";]+)"?/i)?.[1] ??
        "pose_session_report.xlsx";

      const link = document.createElement("a");
      link.href = url;
      link.download = decodeURIComponent(filename);
      link.click();

      URL.revokeObjectURL(url);
    } catch (error) {
      console.error("Report download failed:", error);
      alert(error.message);
    } finally {
      setIsDownloading(false);
    }
  }

  return (
    <div className={styles.sessionPage}>
      {!isFullScreen && (
        <Header>
          {patientName && (
            <h1 className={styles.contextTitle}>{patientName}</h1>
          )}
        </Header>
      )}

      <div className={isFullScreen ? styles.mainFullScreen : styles.main}>
        {!isFullScreen && (
          <h1 className={styles.heading}>
            {started ? "Session In Progress" : "Session Preview"}
          </h1>
        )}
        <div
          className={isFullScreen ? styles.contentFullScreen : styles.content}
        >
          <VideoStream
            title="Camera Preview"
            showHeader={!isFullScreen}
            onFullScreenChange={setIsFullScreen}
            headerContent={
              <div className={styles.statusBar}>
                <p>Status: {started ? "Active" : "Inactive"}</p>
                <img
                  className={styles.statusIcon}
                  src={started ? activeIcon : inactiveIcon}
                  alt={started ? "green active dot" : "red inactive dot"}
                />
              </div>
            }
          />
          {!isFullScreen && (
            <>
              <div className={styles.sideBar}>
                <div className={styles.exerciseList}>
                  <h2 className={styles.sideBarHeading}>Active Exercises</h2>

                  <div className={styles.exerciseCards}>
                    {loadingExercises && (
                      <p className={styles.emptyState}>Loading exercises…</p>
                    )}
                    {!loadingExercises && exerciseError && (
                      <p className={styles.emptyState}>{exerciseError}</p>
                    )}
                    {/* If no exercises calibrated direct user to calibration page */}
                    {!loadingExercises &&
                      !exerciseError &&
                      exercises.length === 0 && (
                      <p className={styles.emptyState}>
                        No saved exercises yet. Click &thinsp;
                        <span
                          className={styles.emptyStateLink}
                          onClick={() => navigate("/calibration")}
                        >
                          here
                        </span>
                        &thinsp; to go to calibration page.
                      </p>
                    )}

                    {/* Otherwise show the "exercise" mappings in sidebar */}
                    {exercises.map((exercise) => (
                      <div
                        key={exercise.name}
                        className={`${styles.exercise} ${
                          matchedExercise === exercise.name
                            ? styles.exerciseActive
                            : ""
                        } ${started && !exercise.enabled ? styles.exerciseInactive : ""}`}
                      >
                        <h3>{exercise.name}</h3>
                        <p>KEY: {exercise.keystroke ?? "—"}</p>

                        <button
                          type="button"
                          className={styles.editBtn}
                          onClick={() =>
                            navigate(
                              `/settings?pose=${encodeURIComponent(exercise.name)}`,
                              { state: { from: "/session" } },
                            )
                          }
                          disabled={started}
                        >
                          Edit Exercise Mapping
                        </button>

                        <input
                          className={
                            started && !exercise.enabled
                              ? styles.checkboxInactive
                              : ""
                          }
                          type="checkbox"
                          checked={exercise.enabled}
                          onChange={() => toggleExercise(exercise.name)}
                          disabled={started}
                        />
                      </div>
                    ))}
                  </div>
                </div>

                <button
                  className={started ? styles.endBtn : styles.startBtn}
                  onClick={handleSessionToggle}
                >
                  {started ? "End Session" : "Start Session"}
                </button>
              </div>
              <button
                className={styles.backBtn}
                onClick={() =>
                  navigate(
                    patientId
                      ? `/patient/${encodeURIComponent(patientId)}`
                      : "/",
                  )
                }
              >
                <img src={backIcon} alt="go back" />
              </button>
            </>
          )}
        </div>
      </div>
      {showSummaryModal && (
        <div
          className={modalStyles.modalOverlay}
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              setShowSummaryModal(false);
            }
          }}
        >
          <div className={modalStyles.modal}>
            <h2 id="sessionSummaryTitle" className={modalStyles.modalTitle}>
              Congratulations!
            </h2>

            <p className={modalStyles.modalDescription}>
              You&apos;ve completed a session.
            </p>

            <div className={modalStyles.summaryStatistics}>
              <span>Total repetitions</span>
              <strong>{sessionSummary?.total_hits ?? 0}</strong>
            </div>

            {sessionSummary?.target_hits &&
              Object.keys(sessionSummary.target_hits).length > 0 && (
              <div className={modalStyles.exerciseSummary}>
                <h3>Exercise Summary</h3>

                {Object.entries(sessionSummary.target_hits).map(
                  ([exerciseName, repetitions]) => (
                    <div
                      key={exerciseName}
                      className={modalStyles.exerciseSummaryRow}
                    >
                      <span>{exerciseName}</span>
                      <strong>{repetitions}</strong>
                    </div>
                  ),
                )}
              </div>
            )}

            <div className={modalStyles.modalActions}>
              <button
                type="button"
                className={modalStyles.cancelButton}
                onClick={() => setShowSummaryModal(false)}
              >
                Close
              </button>

              <button
                type="button"
                className={modalStyles.downloadReportButton}
                onClick={downloadSessionReport}
                disabled={isDownloading}
              >
                {isDownloading ? "Preparing Report..." : "Download Report"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default LaunchSessionPage;
