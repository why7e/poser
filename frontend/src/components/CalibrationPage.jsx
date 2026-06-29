import { useState, useEffect } from "react";
import styles from "../styles/CalibrationPage.module.css";
import { BACKEND_PORT, TOLERANCE_DEGREE, MIN_MATCH_RATIO } from "../constants.jsx";

import captureNowIcon from "../assets/captureNowIcon.png";
import timer3Icon from "../assets/3secsTimerIcon.png";
import timer5Icon from "../assets/5secsTimerIcon.png";
import timer10Icon from "../assets/10secsTimerIcon.png";
import completedRecordingIcon from "../assets/completedRecordingIcon.png";
import savePosesIcon from "../assets/savePosesIcon.png";
import resetIcon from "../assets/resetIcon.png";

function CalibrationPage() {
  const [mirror, setMirror] = useState(false);
  const [streamError, setStreamError] = useState(false);
  const [streamUrl, setStreamUrl] = useState(
    `http://localhost:${BACKEND_PORT}/video`,
  );

  const [poseName, setPoseName] = useState("");
  const [recording, setRecording] = useState(false);
  const [recorded, setRecorded] = useState(false);
  const [message, setMessage] = useState("");

  const [countdownSeconds, setCountdownSeconds] = useState(5);
  const [countdown, setCountdown] = useState(null);

  const [detectingKey, setDetectingKey] = useState(false);
  const [detectedKey, setDetectedKey] = useState("");

  const reconnect = () => {
    setStreamError(false);
    setStreamUrl(`http://localhost:${BACKEND_PORT}/video?time=${Date.now()}`);
  };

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
  const toPynputKey = (e) => {
    const keyMap = {
      " ": "Key.space",
      Enter: "Key.enter",
      Escape: "Key.esc",
      Backspace: "Key.backspace",
      Tab: "Key.tab",
      Shift: "Key.shift",
      Control: "Key.ctrl",
      Alt: "Key.alt",
      Meta: "Key.cmd",
      ArrowUp: "Key.up",
      ArrowDown: "Key.down",
      ArrowLeft: "Key.left",
      ArrowRight: "Key.right",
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
      setMessage(`Detected key: ${pynputKey}`);
    };

    window.addEventListener("keydown", handleKeyDown);

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [detectingKey]);

  const recordPose = async (seconds = countdownSeconds) => {
    if (!poseName.trim()) {
      setMessage("Please enter a pose name.");
      return;
    }

    if (!detectedKey) {
      setMessage("Please detect a key before recording pose.");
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
      <div className={styles.topbar}>
        <div className={styles.topbarLeft}>
          <span className={styles.appName}>Human Controller</span>
        </div>
      </div>

      <div className={styles.main}>
        {!recorded && (
          <div className={styles.displayPanel}>
            <div className={styles.videoPanel}>
              {!streamError && (
                <img
                  id="stream"
                  src={streamUrl}
                  alt="camera stream"
                  className={mirror ? styles.mirror : ""}
                  onError={() => setStreamError(true)}
                />
              )}

              {countdown !== null && (
                <div className={styles.countdown}>
                  <div className={styles.countdownOverlay}>{countdown}</div>
                  <p className={styles.countdownText}>
                    Capturing in {countdown}...{" "}
                  </p>
                </div>
              )}
            </div>

            {streamError && (
              <div className={styles.noStream}>
                <p>No stream — is the server running?</p>
                <p>http://localhost:8000/video</p>
              </div>
            )}
          </div>
        )}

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

        <div className={styles.sideBar}>
          <button className={styles.status}>
            <p className={styles.message}>
              <span
                className={`${styles.dot} ${
                  message === "Load failed" ? styles.redDot : styles.greenDot
                }`}
              >
                ●
              </span>
              {recording ? "Recording..." : message || "Record Target Pose"}
            </p>
          </button>

          {!recorded && (
            <>
              <input
                className={styles.input}
                value={poseName}
                onChange={(e) => setPoseName(e.target.value)}
                placeholder="Pose name"
              />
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
                  ? "Listening..."
                  : detectedKey
                    ? `Detected Key: ${detectedKey}`
                    : "Start Detecting Key"}
              </button>
              <div className={styles.poseMenu}>
                <button className={styles.targetBtn}>Target Pose</button>
                <div className={styles.timerMenuCard}>
                  <button
                    className={styles.timerMenuItem}
                    onClick={() => recordPose(0)}
                    disabled={recording}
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
                    disabled={recording}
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
                    disabled={recording}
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
                    disabled={recording}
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
            {recorded && (
              <>
                <button className={styles.btn} onClick={savePoses}>
                  <img
                    className={styles.icon}
                    src={savePosesIcon}
                    alt="Save Poses Icon"
                  />
                  Save Pose
                </button>
                <button
                  className={styles.btn}
                  onClick={() => {
                    setRecorded(false);
                    setMessage("");
                  }}
                >
                  ↺ Reset Calibration
                </button>
              </>
            )}
            {!recorded && (
              <button className={styles.btn} onClick={reconnect}>
                Reconnect
              </button>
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
  );
}

export default CalibrationPage;
