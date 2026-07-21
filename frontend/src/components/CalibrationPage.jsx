import { useState, useEffect, useMemo } from "react";
import { useNavigate, useLocation } from "react-router-dom";
import styles from "../styles/CalibrationPage.module.css";
import Header from "./Header.jsx";
import VideoStream from "./VideoStream.jsx";
import { toPynputKey } from "../utils/pynputKey.js";
import { BACKEND_PORT } from "../constants.jsx";

import captureNowIcon from "../assets/captureNowIcon.png";
import timer3Icon from "../assets/3secsTimerIcon.png";
import timer5Icon from "../assets/5secsTimerIcon.png";
import timer10Icon from "../assets/10secsTimerIcon.png";
import completedRecordingIcon from "../assets/completedRecordingIcon.png";
import savePosesIcon from "../assets/savePosesIcon.png";

function CalibrationPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const exerciseConfig = location.state?.exerciseConfig;

  const {
    exerciseName = "",
    targetPoseName = "",
    startPoseName = "",
    keystroke: detectedKey = "",
    toleranceDeg = 20,
    minMatchRatio = 0.85,
    selectedLandmarks = null,
    recordStartPose = false,
    recordTargetPose = true,
    overwrite = false,
  } = exerciseConfig || {};

  const [recording, setRecording] = useState(false);
  const [message, setMessage] = useState("");
  const [streamError, setStreamError] = useState(false);

  const [countdownSeconds] = useState(5);
  const [countdown, setCountdown] = useState(null);

  const [videoFullScreen, setVideoFullScreen] = useState(false);

  const [currentPoseType, setCurrentPoseType] = useState(
    recordStartPose ? "start" : "target",
  );

  const [recordedPoses, setRecordedPoses] = useState({
    start: false,
    target: false,
  });

  const requiredPoseTypes = useMemo(() => {
    const poses = [];

    if (recordStartPose) {
      poses.push("start");
    }

    if (recordTargetPose) {
      poses.push("target");
    }

    return poses;
  }, [recordStartPose, recordTargetPose]);

  const allRequiredPosesRecorded = requiredPoseTypes.every(
    (poseType) => recordedPoses[poseType],
  );

  const currentPoseRecorded = recordedPoses[currentPoseType];
  const currentPoseLabel =
    currentPoseType === "start" ? "Start Pose" : "Target Pose";

  const currentPoseName =
    currentPoseType === "start" ? startPoseName : targetPoseName;

  useEffect(() => {
    if (!exerciseConfig) {
      navigate("/add-exercise", { replace: true });
    }
  }, [exerciseConfig, navigate]);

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

  // Function to record pose and add pose name, keystroke and default tolerance degree & min match ratio
  const recordPose = async (seconds = countdownSeconds) => {
    if (!exerciseConfig) {
      setMessage("Exercise configuration is missing.");
      return;
    }

    if (!exerciseName.trim()) {
      setMessage("Exercise name is missing.");
      return;
    }

    if (!currentPoseName) {
      setMessage(`${currentPoseLabel} name is missing.`);
      return;
    }

    if (currentPoseType === "target" && !detectedKey) {
      setMessage("Key binding is missing");
      return;
    }

    if (!recordStartPose && !recordTargetPose) {
      setMessage("No calibration pose was selected.");
      return;
    }

    if (!requiredPoseTypes.includes(currentPoseType)) {
      setMessage("This pose type was not selected for calibration.");
      return;
    }

    if (selectedLandmarks !== null && selectedLandmarks.length < 2) {
      setMessage("Please select at least two connected joints or select all.");
      return;
    }

    try {
      setRecording(true);
      if (seconds > 0) {
        setMessage(`Prepare to record the ${currentPoseLabel.toLowerCase()}.`);
        await startCountdown(seconds);
      }

      setMessage(`Recording ${currentPoseLabel.toLowerCase()}...`);

      // Update this part once backend is done
      const response = await fetch(
        `http://localhost:${BACKEND_PORT}/poses/add`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },

          body: JSON.stringify({
            name: currentPoseName,
            // Only the targe pose triggers the assigned key
            keystroke: currentPoseType === "target" ? detectedKey : null,
            overwrite,
            tolerance_deg: toleranceDeg,
            min_match_ratio: minMatchRatio,
            selected_landmarks: selectedLandmarks,
            start_pose:
              currentPoseType === "target" && recordStartPose
                ? startPoseName
                : null,
          }),
        },
      );

      let data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Server error: ${response.status}`);
      }

      setRecordedPoses((current) => ({
        ...current,
        [currentPoseType]: true,
      }));

      setMessage(`${currentPoseLabel} recorded successfully.`);
    } catch (err) {
      console.error("Failed to record pose:", err);
      setMessage(err.message);
    } finally {
      setRecording(false);
      setCountdown(null);
    }
  };

  const savePoses = async () => {
    if (!allRequiredPosesRecorded) {
      setMessage("Please record all selected poses before saving.");
      return;
    }
    try {
      setMessage("Saving exercise poses...");
      const response = await fetch(
        `http://localhost:${BACKEND_PORT}/poses/save`,
        {
          method: "POST",
        },
      );
      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Server error: ${response.status}`);
      }
      setMessage("Exercise poses saved successfully.");
      navigate("/");
    } catch (error) {
      setMessage(error.message);
    }
  };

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

  const moveToTargetPose = () => {
    setCurrentPoseType("target");
    setMessage("Choose a timer to record the target pose.");
    setCountdown(null);
    setStreamError(false);
  };

  return (
    <>
      {!videoFullScreen && <Header />}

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
            {/* Display completed page when a pose is recorded */}
            {currentPoseRecorded && (
              <div className={styles.completedDisplay}>
                <img
                  className={styles.completedIcon}
                  src={completedRecordingIcon}
                  alt="Completed Recording Icon"
                />
                <p className={styles.completedText}>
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
                {!currentPoseRecorded && (
                  <div className={styles.timerMenuCard}>
                    <button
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

              <div className={styles.bottomBtns}>
                {currentPoseType === "start" && recordedPoses.start && (
                  <>
                    <button
                      type="button"
                      className={styles.btn}
                      onClick={() => resetPose("start")}
                      disabled={recording}
                    >
                      ↺ Redo Start Pose
                    </button>

                    {recordTargetPose ? (
                      <button
                        type="button"
                        className={styles.btn}
                        onClick={moveToTargetPose}
                        disabled={recording}
                      >
                        Continue to Target Pose →
                      </button>
                    ) : (
                      <button
                        type="button"
                        className={styles.btn}
                        onClick={savePoses}
                        disabled={recording}
                      >
                        <img
                          className={styles.saveIcon}
                          src={savePosesIcon}
                          alt="Save Exercise"
                        />
                        Save Exercise
                      </button>
                    )}
                  </>
                )}

                {currentPoseType === "target" && recordedPoses.target && (
                  <>
                    <button
                      type="button"
                      className={styles.btn}
                      onClick={() => resetPose("target")}
                      disabled={recording}
                    >
                      ↺ Redo Target Pose
                    </button>

                    {allRequiredPosesRecorded && (
                      <button
                        type="button"
                        className={styles.btn}
                        onClick={savePoses}
                        disabled={recording}
                      >
                        <img
                          className={styles.saveIcon}
                          src={savePosesIcon}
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
    </>
  );
}

export default CalibrationPage;
