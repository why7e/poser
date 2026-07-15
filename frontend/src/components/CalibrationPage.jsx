import { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import styles from "../styles/CalibrationPage.module.css";
import Header from "./Header.jsx";
import VideoStream from "./VideoStream.jsx";
import { toPynputKey } from "../utils/pynputKey.js";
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

function GroupCheckbox({ checked, indeterminate, onChange }) {
  const checkboxRef = useRef(null);

  useEffect(() => {
    if (checkboxRef.current) {
      checkboxRef.current.indeterminate = indeterminate;
    }
  }, [indeterminate]);

  return (
    <input
      ref={checkboxRef}
      type="checkbox"
      checked={checked}
      onChange={onChange}
    />
  );
}

function CalibrationPage() {
  const navigate = useNavigate();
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

    if (selectedLandmarks !== null && selectedLandmarks.length < 1) {
      setMessage("Please select at least two connected joints or select all.");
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
            selected_landmarks: selectedLandmarks,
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
      // navigate(`/settings?pose=${encodeURIComponent(poseName.trim())}`);
      navigate(`/`);
    } catch (err) {
      console.error("Failed to save poses:", err);
      setMessage(err.message);
    }
  };

  //////// Individual landmark selection implementation /////////////

  // A list of dropdowns for display
  const landmarkGroups = [
    { id: "left_upper", label: "Left Upper Limb" },
    { id: "right_upper", label: "Right Upper Limb" },
    { id: "left_lower", label: "Left Lower Limb" },
    { id: "right_lower", label: "Right Lower Limb" },
  ];

  // Returns all landmarks belonging to one group
  const getGroupLandmarks = (groupId) => {
    return landmarks.filter((landmark) => landmark.group === groupId);
  };

  // Determine whether the group checkbox should appear checked
  const isGroupSelected = (groupId) => {
    // If full body is checked (selectedLandmarks=null)
    // -> All group checkboxes appear checked
    if (selectedLandmarks === null) {
      return true;
    }

    const groupIds = getGroupLandmarks(groupId).map((landmark) => landmark.id);
    // If all landmarks within a group are checked -> Check group checkbox
    return (
      groupIds.length > 0 &&
      groupIds.every((id) => selectedLandmarks.includes(id))
    );
  };

  // Determine whether the group checkbox should appear indeterminate
  const isGroupPartiallySelected = (groupId) => {
    if (selectedLandmarks === null) {
      return false;
    }

    const groupIds = getGroupLandmarks(groupId).map((landmark) => landmark.id);

    // Determine the total number of checked boxes within the group
    const selectedCount = groupIds.filter((id) =>
      selectedLandmarks.includes(id),
    ).length;

    // Appear indeterminate if the number of checked boxes is < total and > 0
    return selectedCount > 0 && selectedCount < groupIds.length;
  };

  // Runs when the user clicks the group checkbox
  const handleGroupChange = (groupId) => {
    // Get a list of all the landmark ids within the group
    const groupIds = getGroupLandmarks(groupId).map((landmark) => landmark.id);

    setSelectedLandmarks((current) => {
      // If full body is selected
      if (current === null) {
        // Convert null into all landmark ids
        // Then remove every ID belongs to the selected group
        const allIds = landmarks.map((landmark) => landmark.id);
        return allIds.filter((id) => !groupIds.includes(id));
      }
      // Check if every ID in this group are already checked
      const groupFullySelected = groupIds.every((id) => current.includes(id));

      // Deselect the whole group if already fully selected
      if (groupFullySelected) {
        return current.filter((id) => !groupIds.includes(id));
      }
      // Add the entire group for none selected and partly selected case
      // Set automatically removes duplicates
      return [...new Set([...current, ...groupIds])];
    });
  };

  // Add landmark ID when a checkbox is checked and vice versa
  // Add all landmarks if selectedLandmarks is null ie. select all
  function handleLandmarkChange(landmarkId) {
    setSelectedLandmarks((current) => {
      // If originally fully selected- add all IDs and remove the one that is clicked
      if (current === null) {
        return landmarks
          .map((landmark) => landmark.id)
          .filter((id) => id !== landmarkId);
      }

      // If already selected, remove the check
      if (current.includes(landmarkId)) {
        return current.filter((id) => id !== landmarkId);
      }

      // Append the checkedID if not selected
      return [...current, landmarkId];
    });
  }

  const [landmarks, setLandmarks] = useState([]);
  // Contain landmark IDs for custom landmark selection
  // null -> select all landmarks and [] for no landmarks selected
  const [selectedLandmarks, setSelectedLandmarks] = useState(null);

  // Fetches the available landmarks from the backend when the page loads
  useEffect(() => {
    async function fetchLandmarks() {
      try {
        const response = await fetch(
          `http://localhost:${BACKEND_PORT}/landmarks`,
        );

        if (!response.ok) {
          throw new Error("Failed to load joints.");
        }

        const data = await response.json();
        setLandmarks(data.landmarks);
      } catch (error) {
        console.error("Failed to load landmarks:", error);
      }
    }

    fetchLandmarks();
  }, []);

  function handleSelectAllChange(event) {
    if (event.target.checked) {
      setSelectedLandmarks(null);
    } else {
      setSelectedLandmarks([]);
    }
  }

  // const quitApp = async () => {
  //   try {
  //     const response = await fetch(`http://localhost:${BACKEND_PORT}/quit`, {
  //       method: "POST",
  //     });

  //     if (!response.ok) {
  //       throw new Error("Server returned an error.");
  //     }
  //   } catch (err) {
  //     console.error("Failed to quit application:", err);
  //   }
  // };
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
                        setMessage("Press anys key...");
                      }}
                      disabled={recording}
                    >
                      {detectingKey
                        ? "Detecting..."
                        : detectedKey
                          ? `Detected Key: ${detectedKey}`
                          : "Click To Start Detecting Key"}
                    </button>
                    <section className={styles.jointSelection}>
                      <p className={styles.stepTitle}>
                        3. Select joints to track
                      </p>
                      <p className={styles.jointDescription}>
                        Select connected joints that should be used when
                        matching this pose.
                      </p>
                      <label
                        className={`${styles.jointCheckbox} ${styles.selectAllCheckbox}`}
                      >
                        <input
                          type="checkbox"
                          checked={selectedLandmarks === null}
                          onChange={handleSelectAllChange}
                        />
                        <span>Full Body</span>
                      </label>

                      <div className={styles.jointGroups}>
                        {landmarkGroups.map((group) => {
                          const groupLandmarks = getGroupLandmarks(group.id);

                          return (
                            <details
                              key={group.id}
                              className={styles.jointDropdown}
                            >
                              <summary className={styles.jointDropdownSummary}>
                                <label
                                  className={styles.groupCheckbox}
                                  // Doesn't open and close the dropdown when clicked
                                  onClick={(event) => event.stopPropagation()}
                                >
                                  <GroupCheckbox
                                    checked={isGroupSelected(group.id)}
                                    indeterminate={isGroupPartiallySelected(
                                      group.id,
                                    )}
                                    onChange={() => handleGroupChange(group.id)}
                                  />

                                  <span>{group.label}</span>
                                </label>

                                <span className={styles.dropdownArrow}>⌄</span>
                              </summary>

                              <div className={styles.jointCheckboxGrid}>
                                {groupLandmarks.map((landmark) => (
                                  <label
                                    key={landmark.id}
                                    className={styles.jointCheckbox}
                                  >
                                    <input
                                      type="checkbox"
                                      checked={
                                        selectedLandmarks === null ||
                                        selectedLandmarks.includes(landmark.id)
                                      }
                                      onChange={() =>
                                        handleLandmarkChange(landmark.id)
                                      }
                                    />

                                    <span>{landmark.label}</span>
                                  </label>
                                ))}
                              </div>
                            </details>
                          );
                        })}
                      </div>
                    </section>
                    <p className={styles.stepTitle}>
                      4. Choose a timer to capture target pose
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
                  {/* <button
                    className={`${styles.btn} ${styles.quit}`}
                    onClick={quitApp}
                  >
                    ⏻ Quit
                  </button> */}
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
