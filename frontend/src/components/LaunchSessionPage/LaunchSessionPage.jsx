import { useState, useEffect } from "react";
import { useNavigate, useSearchParams } from "react-router";
import { BACKEND_PORT } from "../../constants.jsx";
import usePatientName from "../../shared/usePatientName.js";

import styles from "../../styles/LaunchSessionPage.module.css";
import Header from "../Header.jsx";
import VideoStream from "../VideoStream.jsx";
import ExerciseSidebar from "./ExerciseSidebar.jsx";
import SessionSummaryModal from "./SessionSummaryModal.jsx";
import activeIcon from "../../public/active-icon.png";
import inactiveIcon from "../../public/inactive-icon.png";
import backIcon from "../../public/back-icon.png";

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
  const allExercisesSelected =
    exercises.length > 0 && exercises.every((exercise) => exercise.enabled);
  const [loadingExercises, setLoadingExercises] = useState(true);
  const [exerciseError, setExerciseError] = useState("");

  const [matchedExercise, setMatchedExercise] = useState(null);

  // A session must never outlive this page: leaving it should immediately
  // release held keys and reset the pose sequencer on the backend.
  useEffect(() => {
    return () => {
      if (started) {
        fetch(`http://localhost:${BACKEND_PORT}/session/end`, {
          method: "POST",
          keepalive: true,
        }).catch((err) => console.error("Failed to end session on exit:", err));
      }
    };
  }, [started]);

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
   * Function enables or disables every exercise at once
   *  - Updates local state immediately for a responsive UI
   *  - then syncs each changed exercise to the backend in the background
   * @param {boolean} checked - true to enable all, false to disable all
   */
  const toggleAllExercises = (checked) => {
    setExercises((currentExercises) =>
      currentExercises.map((exercise) => ({ ...exercise, enabled: checked })),
    );

    exercises
      .filter((exercise) => exercise.enabled !== checked)
      .forEach((exercise) => {
        fetch(
          `http://localhost:${BACKEND_PORT}/exercises/${encodeURIComponent(exercise.name)}/toggle`,
          { method: "POST" },
        ).catch((err) => console.error("Failed to toggle exercise:", err));
      });
  };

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

  // Navigates back to previous page when back button is pressed
  const handleBack = () => {
    navigate(-1);
  };

  return (
    <div className={styles.sessionPage}>
      {!isFullScreen && (
        <Header>
          {/* Show patient's name in the header */}
          {patientName && (
            <h1 className={styles.contextTitle}>{patientName}</h1>
          )}
        </Header>
      )}

      {/* Show user if they are currently in a session or not */}
      <div className={isFullScreen ? styles.mainFullScreen : styles.main}>
        {!isFullScreen && (
          <h1 className={styles.heading}>
            {started ? "Session In Progress" : "Session Preview"}
          </h1>
        )}

        <div
          className={
            isFullScreen ? styles.contentFullScreen : styles.content
          }
        >
          {/* Show session status i.e. whether user is in active session or not */}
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
              {/* exercise list rendering and interactions done in the sidebar */}
              <ExerciseSidebar
                exercises={exercises}
                loading={loadingExercises}
                error={exerciseError}
                started={started}
                matchedExercise={matchedExercise}
                allExercisesSelected={allExercisesSelected}
                onToggleExercise={toggleExercise}
                onToggleAllExercises={toggleAllExercises}
                onEditExercise={(exerciseName) =>
                  navigate(
                    `/editExercise?exercise=${encodeURIComponent(exerciseName)}`,
                    { state: { from: "/session" } },
                  )
                }
                onCalibration={() => navigate("/calibration")}
                onSessionToggle={handleSessionToggle}
              />

              <button
                className={styles.backBtn}
                onClick={handleBack}
              >
                <img src={backIcon} alt="go back" />
              </button>
            </>
          )}
        </div>
      </div>
      
      {/* Display a exercise log summary once the session has been completed */}
      <SessionSummaryModal
        open={showSummaryModal}
        summary={sessionSummary}
        isDownloading={isDownloading}
        onClose={() => setShowSummaryModal(false)}
        onDownload={downloadSessionReport}
      />
    </div>
  );
}

export default LaunchSessionPage;
