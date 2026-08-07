import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router";
import styles from "../styles/AddNewExercisePage.module.css";
import modalStyles from "../styles/Modal.module.css";
import Header from "./Header.jsx";
import { toPynputKey, formatKeyDisplay } from "../utils/pynputKey.js";
import {
  BACKEND_PORT,
  MIN_MATCH_RATIO,
  TOLERANCE_DEG,
} from "../constants.jsx";
import usePatientName from "../hooks/usePatientName.js";
import backIcon from "../public/back-icon.png";

const DETECTION_GROUP_META = [
  { id: "left_upper", label: "Upper Left Limb" },
  { id: "right_upper", label: "Upper Right Limb" },
  { id: "left_lower", label: "Lower Left Limb" },
  { id: "right_lower", label: "Lower Right Limb" },
];

/**
 * AddNewExercisePage: form for configuring a brand new exercise mapping
 * (name, key binding, detection area, sensitivity, pose options) before
 * handing off to the CalibrationPage to actually record the poses
 * Reads an optional `:patientId` route param; when present, the exercise
 * is scoped to that patient rather than saved globally
 */
function AddNewExercisePage() {
  const navigate = useNavigate();
  const { patientId } = useParams();
  const patientName = usePatientName(patientId);
  const patientExercisePath = patientId
    ? `/patients/${encodeURIComponent(patientId)}/exercises`
    : "/exercises";
  const backDestination = patientId
    ? `/patient/${encodeURIComponent(patientId)}`
    : "/";

  const [exerciseName, setExerciseName] = useState("");
  const [detectingKey, setDetectingKey] = useState(false);
  const [detectedKey, setDetectedKey] = useState("");
  const [message, setMessage] = useState("");
  const [showOverwriteModal, setShowOverwriteModal] = useState(false);
  const [checkingExerciseName, setCheckingExerciseName] = useState(false);
  const [toleranceDeg, setToleranceDeg] = useState(TOLERANCE_DEG);
  const [minMatchRatio, setMinMatchRatio] = useState(MIN_MATCH_RATIO);
  const [holdDurationSeconds, setHoldDurationSeconds] = useState(0);
  const [recordStartPose, setRecordStartPose] = useState(true);
  const [landmarks, setLandmarks] = useState([]);
  // null = all joints selected (same as edit page)
  const [selectedLandmarks, setSelectedLandmarks] = useState(null);

  const toleranceFill = `${(toleranceDeg / 45) * 100}%`;
  const ratioFill = `${((minMatchRatio - 0.5) / 0.5) * 100}%`;
  const holdDurationFill = `${(holdDurationSeconds / 10) * 100}%`;

  const detectionGroups = DETECTION_GROUP_META.map((group) => ({
    ...group,
    joints: landmarks
      .filter((landmark) => landmark.group === group.id)
      .map((landmark) => ({
        id: landmark.id,
        label: landmark.label,
      })),
  }));

  /**
   * Function creates the exercise record on the backend (as a not-yet-enabled 
   * draft to be filled in with poses during calibration)
   * @param {boolean} overwrite - if true, replaces an existing exercise with
   *   the same name instead of failing.
   * @returns {Promise<object>} the created exercise record.
   * @throws if the request fails.
   */
  const createExercise = async (overwrite = false) => {
    const trimmedName = exerciseName.trim();

    const response = await fetch(
      `http://localhost:${BACKEND_PORT}${patientExercisePath}`,
      {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          name: trimmedName,
          keystroke: detectedKey,
          tolerance_deg: toleranceDeg,
          min_match_ratio: minMatchRatio,
          hold_duration_seconds: holdDurationSeconds,
          selected_landmarks: selectedLandmarks,
          enabled: false,
          overwrite,
        }),
      },
    );

    const data = await response.json();

    if (!response.ok) {
      throw new Error(
        data.detail || data.error || `Server error: ${response.status}`,
      );
    }

    return data.exercise;
  };

  // While detecting a key binding, listen for the next keydown and resolve
  // it to a pynput-compatible key name.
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
      setMessage("");
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [detectingKey]);

  // Load the list of trackable joints/landmarks on mount
  useEffect(() => {
    const fetchLandmarks = async () => {
      try {
        const response = await fetch(
          `http://localhost:${BACKEND_PORT}/landmarks`,
        );
        if (!response.ok) {
          throw new Error("Failed to load joints.");
        }
        const data = await response.json();
        setLandmarks(data.landmarks ?? []);
      } catch (error) {
        console.error("Failed to load landmarks:", error);
      }
    }

    fetchLandmarks();
  }, []);


  /**
   * Function validates the form, checks whether an exercise with this name
   * already exists (and overwrite if so), creates the exercise, and
   * navigates to the calibration page to record pose(s).
   */
  const startCalibration = async () => {
    const trimmedName = exerciseName.trim();

    if (!trimmedName) {
      setMessage("Please enter an exercise name.");
      return;
    }

    if (!detectedKey) {
      setMessage("Please assign a key.");
      return;
    }

    if (selectedLandmarks !== null && selectedLandmarks.length < 2) {
      setMessage("Please select at least two joints.");
      return;
    }

    try {
      setCheckingExerciseName(true);
      setMessage("Checking exercise name...");

      const response = await fetch(
        patientId
          ? `http://localhost:${BACKEND_PORT}${patientExercisePath}`
          : `http://localhost:${BACKEND_PORT}/exercises/exists?name=${encodeURIComponent(trimmedName)}`,
      );

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          data.error || data.detail || `Server error: ${response.status}`,
        );
      }

      const exerciseExists = patientId
        ? (data.exercises || []).some(
          (exercise) => exercise.name.trim() === trimmedName,
        )
        : data.exists;

      if (exerciseExists) {
        setShowOverwriteModal(true);
        setMessage("");
        return;
      }

      await createExercise(false);
      navigateToCalibration();
    } catch (error) {
      setMessage(error.message);
    } finally {
      setCheckingExerciseName(false);
    }
  };

  // Function confirms overwriting an existing exercise of the same name and
  // then proceeds to calibration
  const confirmOverwrite = async () => {
    try {
      setShowOverwriteModal(false);
      setCheckingExerciseName(true);
      setMessage("Overwriting exercise...");

      await createExercise(true);
      navigateToCalibration();
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Failed to overwrite exercise.",
      );
    } finally {
      setCheckingExerciseName(false);
    }
  };

  // Function cancels the overwrite prompt, prompting the user to pick a
  // different name
  const cancelOverwrite = () => {
    setShowOverwriteModal(false);
    setMessage("Please enter a different exercise name.");
  };

  // Function navigates to the calibration page, passing along the exercise 
  // config needed to record its poses
  const navigateToCalibration = () => {
    const trimmedName = exerciseName.trim();
    const patientDetailsPath = patientId
      ? `/patient/${encodeURIComponent(patientId)}`
      : "/";
    navigate("/calibration", {
      state: {
        exerciseConfig: {
          exerciseName: trimmedName,
          recordStartPose,
          patientId: patientId || null,
          returnPath: patientDetailsPath,
        },
      },
    });
  };

  // Function selects full body (all joints, represented as null) or clears selection
  const toggleFullBody = (checked) => {
    if (checked) {
      setSelectedLandmarks(null);
    } else {
      setSelectedLandmarks([]);
    }
  }

  // Function returns whether a given joint id is currently selected
  const isJointSelected = (jointId) => {
    if (selectedLandmarks === null) return true;
    return selectedLandmarks.includes(jointId);
  }

  // Function returns how many joints within a detection group are selected
  const getGroupSelectedCount = (group) => {
    if (selectedLandmarks === null) return group.joints.length;
    return group.joints.filter((joint) => selectedLandmarks.includes(joint.id))
      .length;
  }

  // Function returns whether every joint within a detection group is selected
  const isGroupFullySelected = (group) => {
    if (selectedLandmarks === null) return true;
    return (
      group.joints.length > 0 &&
      group.joints.every((joint) => selectedLandmarks.includes(joint.id))
    );
  }

  // Function toggles a single joint's selection on or off
  const toggleJoint = (jointId) => {
    setSelectedLandmarks((current) => {
      if (current === null) {
        return landmarks
          .map((landmark) => landmark.id)
          .filter((id) => id !== jointId);
      }
      if (current.includes(jointId)) {
        return current.filter((id) => id !== jointId);
      }
      return [...current, jointId];
    });
  }

  // Function selects or deselects every joint within a detection group at once
  const toggleGroupSelectAll = (group) => {
    const jointIds = group.joints.map((joint) => joint.id);
    setSelectedLandmarks((current) => {
      if (current === null) {
        const allIds = landmarks.map((landmark) => landmark.id);
        return allIds.filter((id) => !jointIds.includes(id));
      }
      if (jointIds.every((id) => current.includes(id))) {
        return current.filter((id) => !jointIds.includes(id));
      }
      return [...new Set([...current, ...jointIds])];
    });
  }

  return (
    <div className={styles.page}>
      <Header variant="blue">
        {patientName && <h1 className={styles.contextTitle}>{patientName}</h1>}
      </Header>

      <main className={styles.main}>
        {message && (
          <div className={styles.messagePopup} role="status">
            <div className={styles.messageRow}>
              <span className={styles.messageText}>{message}</span>
              <button
                type="button"
                className={styles.messageClose}
                onClick={() => setMessage("")}
                aria-label="Dismiss message"
              >
                ×
              </button>
            </div>
          </div>
        )}

        <div className={styles.columns}>
          <div className={styles.leftColumn}>
            <div className={styles.box}>
              <h2 className={styles.boxTitle}>Exercise Name</h2>
              <input
                className={styles.fieldInput}
                type="text"
                value={exerciseName}
                onChange={(e) => setExerciseName(e.target.value)}
                placeholder="Type out new exercise name"
              />
            </div>

            <div className={styles.box}>
              <div className={styles.detectionTitleRow}>
                <h2 className={styles.boxTitle}>Detection Area</h2>
                <label className={styles.fullBodyOption}>
                  <input
                    type="checkbox"
                    checked={selectedLandmarks === null}
                    onChange={(e) => toggleFullBody(e.target.checked)}
                  />
                  <span>Full Body</span>
                </label>
              </div>
              <p className={styles.description}>
                Select connected joints that should be used when matching this
                exercise
              </p>
              <div className={styles.detectionGrid}>
                {detectionGroups.map((group) => {
                  const selectedCount = getGroupSelectedCount(group);

                  return (
                    <div key={group.id} className={styles.limbCard}>
                      <div className={styles.limbHeader}>
                        <span className={styles.limbTitle}>
                          {selectedCount}/{group.joints.length} {group.label}
                        </span>
                      </div>

                      <div className={styles.limbOptions}>
                        <label className={styles.jointOption}>
                          <input
                            type="checkbox"
                            checked={isGroupFullySelected(group)}
                            onChange={() => toggleGroupSelectAll(group)}
                          />
                          <span>Select All</span>
                        </label>
                        {group.joints.map((joint) => (
                          <label key={joint.id} className={styles.jointOption}>
                            <input
                              type="checkbox"
                              checked={isJointSelected(joint.id)}
                              onChange={() => toggleJoint(joint.id)}
                            />
                            <span>{joint.label}</span>
                          </label>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          <div className={styles.rightColumn}>
            <div className={styles.box}>
              <h2 className={styles.boxTitle}>Key Binding</h2>
              <p className={styles.description}>
                Select the keyboard key that will be automatically triggered
                when the recorded pose is detected
              </p>
              <button
                type="button"
                className={styles.fieldInput}
                onClick={() => {
                  setDetectedKey("");
                  setDetectingKey(true);
                  setMessage("");
                }}
                disabled={detectingKey || checkingExerciseName}
              >
                {detectingKey
                  ? "Press a key..."
                  : formatKeyDisplay(detectedKey) || "Click to set key"}
              </button>
            </div>

            <div className={styles.box}>
              <h2 className={styles.boxTitle}>Sensitivity Thresholds</h2>

              <div className={styles.sensitivitySliders}>
                <div className={styles.sliderGroup}>
                  <p className={styles.sliderLabel}>
                    Joint Angle Tolerance Ranges
                  </p>
                  <input
                    className={styles.slider}
                    type="range"
                    min="0"
                    max="45"
                    value={toleranceDeg}
                    onChange={(e) => setToleranceDeg(Number(e.target.value))}
                    style={{ "--fill": toleranceFill }}
                  />
                  <div className={styles.sliderTicks}>
                    <span>±0°</span>
                    <span>±{toleranceDeg}°</span>
                    <span>±45°</span>
                  </div>
                </div>

                <div className={styles.sliderGroup}>
                  <p className={styles.sliderLabel}>Match Ratio</p>
                  <input
                    className={styles.slider}
                    type="range"
                    min="0.5"
                    max="1"
                    step="0.01"
                    value={minMatchRatio}
                    onChange={(e) => setMinMatchRatio(Number(e.target.value))}
                    style={{ "--fill": ratioFill }}
                  />
                  <div className={styles.sliderTicks}>
                    <span>50%</span>
                    <span>{Math.round(minMatchRatio * 100)}%</span>
                    <span>100%</span>
                  </div>
                </div>

                <div className={styles.sliderGroup}>
                  <p className={styles.sliderLabel}>Hold Duration</p>
                  <input
                    className={styles.slider}
                    type="range"
                    min="0"
                    max="10"
                    step="0.5"
                    value={holdDurationSeconds}
                    onChange={(e) =>
                      setHoldDurationSeconds(Number(e.target.value))
                    }
                    style={{ "--fill": holdDurationFill }}
                  />
                  <div className={styles.sliderTicks}>
                    <span>0s</span>
                    <span>{holdDurationSeconds}s</span>
                    <span>10s</span>
                  </div>
                </div>
              </div>
            </div>

            <div className={styles.box}>
              <h2 className={styles.boxTitle}>Pose Options</h2>
              <p className={styles.description}>
                Every exercise requires a target pose. Optionally, you can
                record a start pose to improve detection accuracy. Once the
                target pose has been detected, it will not be detected again
                until the patient returns to the recorded start pose.
              </p>
              <label className={styles.poseOption}>
                <input
                  type="checkbox"
                  checked={recordStartPose}
                  onChange={(e) => setRecordStartPose(e.target.checked)}
                />
                <span>Include Start Pose (Optional)</span>
              </label>
              <label
                className={`${styles.poseOption} ${styles.poseOptionLocked}`}
              >
                <input type="checkbox" checked disabled readOnly />
                <span>Target Pose (Required)</span>
              </label>
            </div>
          </div>
        </div>

        <div className={styles.bottom}>
          <button
            type="button"
            className={styles.calibrationButton}
            onClick={startCalibration}
            disabled={detectingKey || checkingExerciseName}
          >
            {checkingExerciseName
              ? "Checking Exercise..."
              : "▷ Start Calibration"}
          </button>
        </div>
      </main>

      <button
        type="button"
        className={styles.backButton}
        onClick={() => navigate(backDestination)}
        aria-label="Back"
      >
        <img src={backIcon} alt="" />
      </button>

      {showOverwriteModal && (
        <div
          className={modalStyles.modalOverlay}
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              cancelOverwrite();
            }
          }}
        >
          <div
            className={modalStyles.modal}
            role="dialog"
            aria-modal="true"
            aria-labelledby="overwriteModalTitle"
          >
            <h2 id="overwriteModalTitle" className={modalStyles.modalTitle}>
              Exercise Already Exists
            </h2>

            <p className={modalStyles.modalDescription}>
              An exercise named <strong>{exerciseName.trim()}</strong> already
              exists. Would you like to overwrite the existing exercise?
            </p>

            <div className={modalStyles.modalActions}>
              <button
                type="button"
                className={modalStyles.cancelButton}
                onClick={cancelOverwrite}
              >
                Cancel
              </button>

              <button
                type="button"
                className={modalStyles.confirmButton}
                onClick={confirmOverwrite}
              >
                Overwrite Exercise
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}

export default AddNewExercisePage;
