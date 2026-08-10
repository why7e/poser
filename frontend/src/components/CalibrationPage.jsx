import { useState, useEffect, useMemo, useCallback, useRef } from "react";
import { useNavigate, useLocation } from "react-router";
import styles from "../styles/CalibrationPage.module.css";
import Header from "./Header.jsx";
import VideoStream from "./VideoStream.jsx";
import { BACKEND_PORT } from "../constants.jsx";
import usePatientName from "../shared/usePatientName.js";

import captureNowIcon from "../public/captureNowIcon.png";
import timer3Icon from "../public/3secsTimerIcon.png";
import timer5Icon from "../public/5secsTimerIcon.png";
import timer10Icon from "../public/10secsTimerIcon.png";
import completedRecordingIcon from "../public/completedRecordingIcon.png";
import saveExercisesIcon from "../public/saveExercisesIcon.png";
import backIcon from "../public/back-icon.png";

/**
 * CalibrationPage: records a patient's start and/or target pose for an
 * exercise via the live camera feed, then saves the calibrated exercise.
 *  - Expects `exerciseConfig` in router location state (set by
 * AddNewExercisePage/SettingsPage before navigating here); redirects away
 * if it's missing. If the page is left before saving, the in-progress
 * calibration draft is discarded on the backend.
 */
function CalibrationPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const exerciseConfig = location.state?.exerciseConfig;

  const {
    exerciseName = "",
    recordStartPose = false,
    patientId = null,
    returnPath = null,
  } = exerciseConfig || {};
  
  const patientName = usePatientName(patientId);
  const patientDetailsPath = patientId
    ? `/patient/${encodeURIComponent(patientId)}`
    : "/";
  const saveDestination = returnPath || patientDetailsPath;
  const exerciseApiPath = patientId
    ? `/patients/${encodeURIComponent(patientId)}/exercises`
    : "/exercises";
  const trimmedExerciseName = exerciseName.trim();
  const draftUrl = `http://localhost:${BACKEND_PORT}${exerciseApiPath}/${encodeURIComponent(
    trimmedExerciseName,
  )}/draft`;

  const exerciseSavedRef = useRef(false);
  const discardRequestedRef = useRef(false);

  const [recording, setRecording] = useState(false);
  const [message, setMessage] = useState("");
  const [streamError, setStreamError] = useState(false);

  const [countdownSeconds] = useState(5);
  const [countdown, setCountdown] = useState(null);

  const [videoFullScreen, setVideoFullScreen] = useState(false);

  const [currentPoseType, setCurrentPoseType] = useState(
    location.state?.currentPoseType ?? (recordStartPose ? "start" : "target"),
  );

  const [recordedPoses, setRecordedPoses] = useState(
    location.state?.recordedPoses ?? { start: false, target: false });

  // Target pose is always required and start pose is only required when selected
  const requiredPoseTypes = useMemo(() => {
    return recordStartPose ? ["start", "target"] : ["target"];
  }, [recordStartPose]);

  const allRequiredPosesRecorded = requiredPoseTypes.every(
    (poseType) => recordedPoses[poseType],
  );

  const currentPoseRecorded = recordedPoses[currentPoseType];
  const currentPoseLabel =
    currentPoseType === "start" ? "Start Pose" : "Target Pose";

  // Guards against landing on this page without a valid exercise configurartion
  // (e.g. direct navigation or a page refresh that lost location state)
  useEffect(() => {
    if (!exerciseConfig || !exerciseName.trim()) {
      navigate(
        patientId
          ? `/patient/${encodeURIComponent(patientId)}/exercises/new`
          : "/addExercise",
        { replace: true },
      );
    }
  }, [exerciseConfig, exerciseName, navigate, patientId]);

  // Remounts calibration page with recording progress intact instead of 
  // resetting it if user navigates away to user guide and back
  useEffect(() => {
    navigate(location.pathname, {
      replace: true,
      state: { ...location.state, recordedPoses, currentPoseType },
    });
  }, [recordedPoses, currentPoseType]);

  /**
   * Deletes the in-progress calibration draft on the backend, if one exists
   * and the exercise hasn't already been saved. Safe to call multiple
   * times; only issues the request once
   * @returns {Promise<void>}
   */
  const discardDraft = useCallback(() => {
    if (
      !exerciseConfig ||
      !trimmedExerciseName ||
      exerciseSavedRef.current ||
      discardRequestedRef.current
    ) {
      return Promise.resolve();
    }

    discardRequestedRef.current = true;
    return fetch(draftUrl, {
      method: "DELETE",
      keepalive: true,
    }).catch((error) => {
      // A closed desktop window also terminates the backend process, so there
      // is no persistent draft to recover if this best-effort request fails.
      console.error("Failed to discard exercise draft:", error);
    });
  }, [draftUrl, exerciseConfig, trimmedExerciseName]);

  // Discard the calibration draft if the user closes the tab/window.
  // (Explicit exits are handled by handleBack; in-app navigation to another
  // route, e.g. the user guide, should NOT discard the draft — the user may
  // come straight back via browser-back with this component's state intact.)
  useEffect(() => {
    const handlePageHide = () => {
      void discardDraft();
    };
    window.addEventListener("pagehide", handlePageHide);

    return () => {
      window.removeEventListener("pagehide", handlePageHide);
    };
  }, [discardDraft]);

  // Function returns back to the page clincian was originally from
  const handleBack = async () => {
    await discardDraft();

    // if user was from edit exercise and doesn't want to redo calibration return to edit page
    const returnToEditExercise =
      location.state?.returnToEditExercise || location.state?.returnToSettings;

    if (returnToEditExercise) {
      navigate(returnToEditExercise, {
        replace: true,
        state: { from: location.state?.from || "/session" },
      });
      return;
    }

    navigate(
      patientId
        ? `/patient/${encodeURIComponent(patientId)}/exercises/new`
        : "/addExercise",
      {
        replace: true,
        state: { exerciseConfig }, // preserve what the clinician had entered
      },
    );
  };

  /**
   * Function run a visual countdown, updating `countdown` state each second
   * @param {number} seconds - length of the countdown
   * @returns {Promise<void>} resolves once the countdown reaches zero
   */
  const startCountdown = (seconds) => {
    return new Promise((resolve) => {
      let timeLeft = seconds;
      setCountdown(timeLeft);

      const timer = setInterval(() => {
        timeLeft -= 1;
        setCountdown(timeLeft);

        if (timeLeft <= 0) {
          clearInterval(timer);
          setCountdown(null);
          resolve();
        }
      }, 1000);
    });
  };

  /**
   * Function to capture the current pose (start or target) from the live camera 
   * feed (optionally after a countdown) and records it on the backend
   *  - add pose name, keystroke and default tolerance degree & min match ratio
   * @param {number} seconds - countdown length before capture; 0 captures
   *   immediately.
   */
  const recordPose = async (seconds = countdownSeconds) => {
    if (!exerciseConfig) {
      setMessage("Exercise configuration is missing.");
      return;
    }
    if (!trimmedExerciseName.trim()) {
      setMessage("Exercise name is missing.");
      return;
    }

    if (!requiredPoseTypes.includes(currentPoseType)) {
      setMessage("This pose type was not selected for calibration.");
      return;
    }

    try {
      setRecording(true);
      setStreamError(false);
      if (seconds > 0) {
        setMessage(`Prepare to record the ${currentPoseLabel.toLowerCase()}.`);
        await startCountdown(seconds);
      }

      setMessage(`Recording ${currentPoseLabel.toLowerCase()}...`);

      // Update this part once backend is done
      const response = await fetch(
        `http://localhost:${BACKEND_PORT}${exerciseApiPath}/${encodeURIComponent(
          trimmedExerciseName,
        )}/poses/${currentPoseType}`,
        {
          method: "POST",
        },
      );

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Server error: ${response.status}`);
      }

      setRecordedPoses((current) => ({
        ...current,
        [currentPoseType]: true,
      }));

      setMessage(`${currentPoseLabel} recorded successfully.`);
    } catch (err) {
      setMessage(err.message);
    } finally {
      setRecording(false);
      setCountdown(null);
    }
  };

  /**
   * Function finalises calibration once all required poses are recorded
   * then saves the exercise, drops any stale start pose left over from target-only
   * recalibration, and navigates back to wherever calibration was launched
   * from (or to the settings page if this was a redo)
   */
  const saveExercises = async () => {
    if (!allRequiredPosesRecorded) {
      setMessage("Please record all selected poses before saving.");
      return;
    }
    try {
      setMessage("Saving exercise poses...");
      const response = await fetch(
        `http://localhost:${BACKEND_PORT}${exerciseApiPath}/save`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({ name: trimmedExerciseName }),
        },
      );
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Server error: ${response.status}`);
      }

      // Target-only recalibration: drop the old start pose after poses are saved.
      if (!recordStartPose) {
        const deleteRes = await fetch(
          `http://localhost:${BACKEND_PORT}/exercises/${encodeURIComponent(
            exerciseName.trim(),
          )}/poses/start`,
          { method: "DELETE" },
        );
        if (!deleteRes.ok) {
          const deleteData = await deleteRes.json().catch(() => ({}));
          throw new Error(
            deleteData.error ||
              deleteData.detail ||
              "Could not remove start pose.",
          );
        }
      }

      setMessage("Exercise poses saved successfully.");
      exerciseSavedRef.current = true;
      // Undo calibration -> edit exercise (also accept old returnToSettings).
      const returnToEditExercise =
        location.state?.returnToEditExercise || location.state?.returnToSettings;
      const returnFrom = location.state?.from;
      if (returnToEditExercise) {
        navigate(returnToEditExercise, {
          state: {
            from: returnFrom || "/session",
            calibrationComplete: true,
          },
        });
      } else {
        navigate(saveDestination, { replace: true });
      }
    } catch (error) {
      setMessage(error.message);
    }
  };

  /**
   * Function to clear a recorded pose so it can be re-captured and switch the
   * active pose type to it
   * @param {"start"|"target"} poseType - which pose to reset
   */
  const resetPose = (poseType) => {
    setRecordedPoses((current) => ({
      ...current,
      [poseType]: false,
    }));
    setCurrentPoseType(poseType);
    setCountdown(null);
    setMessage(
      `Record the ${poseType === "start" ? "start pose" : "target pose"} again.`,
    );
    setStreamError(false);
  };

  // Function to advance from the start pose step to the target pose step
  const moveToTargetPose = () => {
    setCurrentPoseType("target");
    setCountdown(null);
    setStreamError(false);
  };

  return (
    <>
      {!videoFullScreen && (
        <Header>
          {/* Show both patient's name and exercise name in header */}
          {patientName && exerciseName && (
            <h1 className={styles.contextTitle}>
              {patientName} <span aria-hidden="true">|</span> {exerciseName}
            </h1>
          )}
        </Header>
      )}

      <div className={videoFullScreen ? styles.mainFullScreen : styles.main}>
        {/* Display video stream when no poses are recorded yet */}
        {!currentPoseRecorded && (
          <VideoStream
            title={`Record ${currentPoseLabel}`}
            showHeader={!videoFullScreen}
            headerContent={
              <div className={styles.statusBar}>
                <p>
                  {recording && countdown != null
                    ? `Capturing in ${countdown}...`
                    : message}
                </p>
              </div>
            }
            onLoadFailed={() => {
              setMessage("Video stream failed to load");
              setStreamError(true);
            }}
            onFullScreenChange={setVideoFullScreen}
            onReconnect={() => {
              setStreamError(false);
              setMessage("Video stream connected.");
            }}
          >
            {/* Display countdown overlay when recording countdown starts */}
            {countdown !== null && (
              <div className={styles.countdownOverlay}>{countdown}</div>
            )}
          </VideoStream>
        )}

        {!videoFullScreen && (
          <>
            {/* Display completed page when a pose is recorded successfully */}
            {currentPoseRecorded && (
              <div className={styles.completedDisplay}>
                <img
                  data-testid="captureCompletedIcon"
                  className={styles.completedIcon}
                  src={completedRecordingIcon}
                  alt="Completed Recording Icon"
                />
                <p
                  data-testid="captureCompletedText"
                  className={styles.completedText}
                >
                  {" "}
                  {currentPoseLabel} Recording Completed!
                </p>
              </div>
            )}
            <div className={styles.sideBar}>
              <p className={styles.stepTitle}>
                {currentPoseRecorded
                  ? `${currentPoseLabel} recorded successfully`
                  : `Choose a timer to capture the ${currentPoseLabel.toLowerCase()}`}
              </p>

              {/* Show pose options that can be recorded (start, target) */}
              <div className={styles.poseMenu}>
                <div className={styles.poseTypeButtons}>
                  {currentPoseType === "start" && !recordedPoses.start && (
                    <button
                      type="button"
                      className={styles.poseTypeBtn}
                      onClick={() => setCurrentPoseType("start")}
                      disabled={recording}
                    >
                      Start Pose
                    </button>
                  )}

                  {currentPoseType === "target" && !recordedPoses.target && (
                    <button
                      type="button"
                      className={styles.poseTypeBtn}
                      onClick={() => setCurrentPoseType("target")}
                      disabled={recording}
                    >
                      Target Pose
                    </button>
                  )}
                </div>
                {/* Display a countdown timer to show amount of time for clincian to capture pose */}
                {!currentPoseRecorded && (
                  <div className={styles.timerMenuCard}>
                    <button
                      data-testid="captureNowButton"
                      className={styles.timerMenuItem}
                      onClick={() => recordPose(0)}
                      disabled={recording || streamError}
                    >
                      <img
                        className={styles.icon}
                        src={captureNowIcon}
                        alt="Capture Now Icon"
                      />
                      <span>Capture Now</span>
                    </button>
                    <button
                      data-testid="threeSecsTimerButton"
                      className={styles.timerMenuItem}
                      onClick={() => recordPose(3)}
                      disabled={recording || streamError}
                    >
                      <img
                        className={styles.icon}
                        src={timer3Icon}
                        alt="3secs Timer Icon"
                      />
                      <span>Start 3s Timer</span>
                    </button>
                    <button
                      data-testid="fiveSecsTimerButton"
                      className={`${styles.timerMenuItem} ${styles.active}`}
                      onClick={() => recordPose(5)}
                      disabled={recording || streamError}
                    >
                      <img
                        className={styles.icon}
                        src={timer5Icon}
                        alt="5secsTimerIcon"
                      />

                      <span>Start 5s Timer</span>
                    </button>

                    <button
                      data-testid="tenSecsTimerButton"
                      className={styles.timerMenuItem}
                      onClick={() => recordPose(10)}
                      disabled={recording || streamError}
                    >
                      <img
                        className={styles.icon}
                        src={timer10Icon}
                        alt="10secsTimerIcon"
                      />

                      <span>Start 10s Timer</span>
                    </button>
                  </div>
                )}
              </div>
              
              {/* Display options to redo start pose or capture target pose */}
              <div className={styles.bottomBtns}>
                {currentPoseType === "start" && recordedPoses.start && (
                  <>
                    <button
                      data-testid="redoStartPoseButton"
                      type="button"
                      className={styles.btn}
                      onClick={() => resetPose("start")}
                      disabled={recording}
                    >
                      ↺ Redo Start Pose
                    </button>
                    <button
                      data-testid="continueToTargetPoseButton"
                      type="button"
                      className={styles.btn}
                      onClick={moveToTargetPose}
                      disabled={recording}
                    >
                      Continue to Target Pose →
                    </button>
                  </>
                )}

                {/* Display option to redo target pose or save calibrated exercise */}
                {currentPoseType === "target" && recordedPoses.target && (
                  <>
                    <button
                      data-testid="redoTargetPoseButton"
                      type="button"
                      className={styles.btn}
                      onClick={() => resetPose("target")}
                      disabled={recording}
                    >
                      ↺ Redo Target Pose
                    </button>

                    {allRequiredPosesRecorded && (
                      <button
                        data-testid="saveExerciseButton"
                        type="button"
                        className={styles.btn}
                        onClick={saveExercises}
                        disabled={recording}
                      >
                        <img
                          className={styles.saveIcon}
                          src={saveExercisesIcon}
                          alt="Save Exercise"
                        />
                        Save Exercise
                      </button>
                    )}
                  </>
                )}
              </div>
            </div>
          </>
        )}
      </div>

      {!videoFullScreen && (
        <button
          type="button"
          className={styles.backButton}
          onClick={handleBack}
          aria-label="Back"
          disabled={recording}
        >
          <img src={backIcon} alt="" />
        </button>
      )}
    </>
  );
}

export default CalibrationPage;
