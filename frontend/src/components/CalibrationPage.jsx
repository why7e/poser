import { useState, useEffect } from "react";
import styles from "../styles/CalibrationPage.module.css";
import Header from "./Header.jsx";
import VideoStream from "./VideoStream.jsx";
import {
  BACKEND_PORT,
  TOLERANCE_DEGREE,
  MIN_MATCH_RATIO,
} from "../constants.jsx";

import captureNowIcon from "../assets/captureNowIcon.png";
import timer3Icon from "../assets/3secsTimerIcon.png";
import timer5Icon from "../assets/5secsTimerIcon.png";
import timer10Icon from "../assets/10secsTimerIcon.png";
import completedRecordingIcon from "../assets/completedRecordingIcon.png";
import savePosesIcon from "../assets/savePosesIcon.png";

function CalibrationPage() {
  const [poseName, setPoseName] = useState("");
  const [recording, setRecording] = useState(false);
  const [recorded, setRecorded] = useState(false);
  const [message, setMessage] = useState("");
  const [streamError, setStreamError] = useState(false);

  const [countdownSeconds] = useState(5);
  const [countdown, setCountdown] = useState(null);

  const [detectingKey, setDetectingKey] = useState(false);
  const [detectedKey, setDetectedKey] = useState("");

  const [videoFullScreen, setVideoFullScreen] = useState(false);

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

  // Function to convert the detected key into the pynput format
  // Does not distinguish between right/left variations of keys like shift, can add in next sprint if needed
  const toPynputKey = (e) => {
    const keyMap = {
      " ": "space",
      Enter: "enter",
      Escape: "esc",
      Backspace: "backspace",
      Tab: "tab",
      Delete: "delete",
      Shift: "shift",
      Control: "ctrl",
      Alt: "alt",
      Meta: "cmd",
      ArrowUp: "up",
      ArrowDown: "down",
      ArrowLeft: "left",
      ArrowRight: "right",
      CapsLock: "caps_lock",
      Home: "home",
      End: "end",
      PageUp: "page_up",
      PageDown: "page_down",
      Insert: "insert",
    };

    if (keyMap[e.key]) {
      return keyMap[e.key];
    }

    if (e.key.length === 1) {
      return e.key.toLowerCase();
    }

    return null;
  };

  // Key input listener, and covert key to pynput format before storing to state 'detectedKey'
  useEffect(() => {
    if (!detectingKey) return;

    const handleKeyDown = (e) => {
      if (e.target.tagName === "INPUT") return;

      const pynputKey = toPynputKey(e);

      if (!pynputKey) {
        setMessage(`Unsupported key: ${e.key}`);
        return;
      }

      setDetectedKey(pynputKey);
      setDetectingKey(false);
      setMessage(`Choose a timer`);
    };

    window.addEventListener("keydown", handleKeyDown);

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [detectingKey]);

  // Function to record pose and add pose name, keystroke and default tolerance degree & min match ratio
  const recordPose = async (seconds = countdownSeconds) => {
    if (!poseName.trim()) {
      setMessage("Please enter a pose name.");
      return;
    }

    if (!detectedKey) {
      setMessage("Please assign a key before recording pose.");
      return;
    }

    try {
      setRecording(true);
      if (seconds > 0) {
        await startCountdown(seconds);
      }

      setMessage("Recording pose...");

      const response = await fetch(
        `http://localhost:${BACKEND_PORT}/poses/add`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },

          body: JSON.stringify({
            name: poseName.trim(),
            keystroke: detectedKey || null,
            overwrite: true,
            tolerance_deg: TOLERANCE_DEGREE,
            min_match_ratio: MIN_MATCH_RATIO,
          }),
        },
      );

      let data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `Server error: ${response.status}`);
      }

      setMessage(`Pose "${data.name}" recorded successfully.`);
      setRecorded(true);
    } catch (err) {
      console.error("Failed to record pose:", err);
      setMessage(err.message);
    } finally {
      setRecording(false);
      setCountdown(null);
    }
  };

  // Save poses to database
  const savePoses = async () => {
    try {
      setMessage("Saving poses...");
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
      setMessage("Pose saved successfully!");
    } catch (err) {
      console.error("Failed to save poses:", err);
      setMessage(err.message);
    }
  };

  const quitApp = async () => {
    try {
      const response = await fetch(`http://localhost:${BACKEND_PORT}/quit`, {
        method: "POST",
      });

      if (!response.ok) {
        throw new Error("Server returned an error.");
      }
    } catch (err) {
      console.error("Failed to quit application:", err);
    }
  };
  return (
    <>
      {!videoFullScreen && <Header />}

      <div className={videoFullScreen ? styles.mainFullScreen : styles.main}>
        {/* Display video stream when no poses are recorded yet */}
        {!recorded && (
          <VideoStream
            title="Record Target Pose"
            showHeader={!videoFullScreen}
            headerContent={
              <div className={styles.statusBar}>
                <p>{recording ? `Capturing in ${countdown}...` : ""}</p>
              </div>
            }
            onLoadFailed={() => {
              setMessage("Load failed");
              setStreamError(true);
            }}
            onFullScreenChange={setVideoFullScreen}
            onReconnect={() => setStreamError(false)}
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
            {recorded && (
              <div className={styles.completedDisplay}>
                <img
                  className={styles.completedIcon}
                  src={completedRecordingIcon}
                  alt="Completed Recording Icon"
                />
                <p className={styles.completedText}>Recording Completed!</p>
              </div>
            )}
            {/* Display sidebar content with status display for both recording and completed pages */}
            <div className={styles.sideBar}>
              <div className={styles.sideBarContent}>
                <button className={styles.status}>
                  <p className={styles.message}>
                    <span
                      className={`${styles.dot} ${
                        message === "Load failed"
                          ? styles.redDot
                          : styles.greenDot
                      }`}
                    >
                      ●
                    </span>
                    {recording
                      ? "Recording..."
                      : message || "Record Target Pose"}
                  </p>
                </button>
                {/* Display input fields and timer options at pre-recording stage */}
                {!recorded && (
                  <>
                    <p className={styles.stepTitle}>1. Enter pose name</p>
                    <input
                      className={styles.input}
                      value={poseName}
                      onChange={(e) => setPoseName(e.target.value)}
                      placeholder="Pose name"
                    />
                    <p className={styles.stepTitle}>2. Choose control key</p>
                    <button
                      className={styles.btn}
                      onClick={() => {
                        setDetectedKey("");
                        setDetectingKey(true);
                        setMessage("Press any key...");
                      }}
                      disabled={recording}
                    >
                      {detectingKey
                        ? "Detecting..."
                        : detectedKey
                          ? `Detected Key: ${detectedKey}`
                          : "Click To Start Detecting Key"}
                    </button>
                    <p className={styles.stepTitle}>
                      3. Choose a timer to capture target pose
                    </p>
                    <div className={styles.poseMenu}>
                      <button className={styles.targetBtn}>Target Pose</button>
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
                    </div>
                  </>
                )}
                <div className={styles.bottomBtns}>
                  {/* Display save and reset calibration buttons after a pose is recorded */}
                  {recorded && (
                    <>
                      <button className={styles.btn} onClick={savePoses}>
                        <img
                          className={styles.saveIcon}
                          src={savePosesIcon}
                          alt="Save Poses Icon"
                        />
                        Save Pose
                      </button>
                      <button
                        className={styles.btn}
                        onClick={() => {
                          setRecorded(false);
                          setCountdown(null);
                          setMessage("");
                          setStreamError(false);
                        }}
                      >
                        ↺ Reset Calibration
                      </button>
                    </>
                  )}
                  <button
                    className={`${styles.btn} ${styles.quit}`}
                    onClick={quitApp}
                  >
                    ⏻ Quit
                  </button>
                </div>
              </div>
            </div>
          </>
        )}
      </div>
    </>
  );
}

export default CalibrationPage;
