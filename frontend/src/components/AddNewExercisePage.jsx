import { useState, useEffect, useRef } from "react";
import { useNavigate, useParams } from "react-router-dom";
import styles from "../styles/AddNewExercisePage.module.css";
import Header from "./Header.jsx";
import { toPynputKey } from "../utils/pynputKey.js";
import { BACKEND_PORT } from "../constants.jsx";
import usePatientName from "./shared/usePatientName.js";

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

function AddNewExercisePage() {
  const navigate = useNavigate();
  const { patientId } = useParams();
  const patientName = usePatientName(patientId);
  const patientExercisePath = patientId
    ? `/patients/${encodeURIComponent(patientId)}/exercises`
    : "/exercises";
  const [exerciseName, setExerciseName] = useState("");

  const [detectingKey, setDetectingKey] = useState(false);
  const [detectedKey, setDetectedKey] = useState("");

  const [message, setMessage] = useState(
    "Enter the exercise details to begin calibration",
  );
  const [isRedStatus, setRedStatus] = useState(false);

  const [showOverwriteModal, setShowOverwriteModal] = useState(false);
  const [checkingExerciseName, setCheckingExerciseName] = useState(false);

  const [toleranceDeg, setToleranceDeg] = useState(20);
  const [minMatchRatio, setMinMatchRatio] = useState(0.85);
  const toleranceFill = `${(toleranceDeg / 45) * 100}%`;
  const ratioFill = `${((minMatchRatio - 0.5) / 0.5) * 100}%`;

  const [recordStartPose, setRecordStartPose] = useState(true);

  const createExercise = async (overwrite = false) => {
    const trimmedName = exerciseName.trim();

    const response = await fetch(`http://localhost:${BACKEND_PORT}${patientExercisePath}`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
      },
      body: JSON.stringify({
        name: trimmedName,
        keystroke: detectedKey,
        tolerance_deg: toleranceDeg,
        min_match_ratio: minMatchRatio,
        selected_landmarks: selectedLandmarks,
        enabled: false,
        overwrite,
      }),
    });

    const data = await response.json();

    if (!response.ok) {
      throw new Error(
        data.detail || data.error || `Server error: ${response.status}`,
      );
    }

    return data.exercise;
  };
  // Key input listener, and covert key to pynput format before storing to state 'detectedKey'
  useEffect(() => {
    if (!detectingKey) return;

    const handleKeyDown = (e) => {
      if (e.target.tagName === "INPUT") return;

      const pynputKey = toPynputKey(e);

      if (!pynputKey) {
        setMessage(`Unsupported key: ${e.key}`);
        setRedStatus(true);
        return;
      }

      setDetectedKey(pynputKey);
      setDetectingKey(false);
      setMessage("Key detected");
      setRedStatus(false);
    };

    window.addEventListener("keydown", handleKeyDown);

    return () => {
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [detectingKey]);

  const startCalibration = async () => {
    const trimmedName = exerciseName.trim();

    if (!trimmedName) {
      setMessage("Please enter an exercise name.");
      setRedStatus(true);
      return;
    }

    if (!detectedKey) {
      setMessage("Please assign a key.");
      setRedStatus(true);
      return;
    }

    if (selectedLandmarks !== null && selectedLandmarks.length < 2) {
      setMessage("Please select at least two joints or select Full Body.");
      setRedStatus(true);
      return;
    }

    try {
      setCheckingExerciseName(true);
      setMessage("Checking exercise name...");
      setRedStatus(false);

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
        setMessage("An exercise with this name already exists.");
        setRedStatus(true);
        return;
      }
      await createExercise(false);
      navigateToCalibration(false);
    } catch (error) {
      setMessage(error.message);
      setRedStatus(true);
    } finally {
      setCheckingExerciseName(false);
    }
  };
  const confirmOverwrite = async () => {
    try {
      setShowOverwriteModal(false);
      setCheckingExerciseName(true);
      setMessage("Overwriting exercise...");
      setRedStatus(false);

      await createExercise(true);

      navigateToCalibration();
    } catch (error) {
      setMessage(
        error instanceof Error
          ? error.message
          : "Failed to overwrite exercise.",
      );
      setRedStatus(true);
    } finally {
      setCheckingExerciseName(false);
    }
  };

  const cancelOverwrite = () => {
    setShowOverwriteModal(false);
    setMessage("Please enter a different exercise name.");
    setRedStatus(true);
  };

  const navigateToCalibration = (overwrite = false) => {
    const trimmedName = exerciseName.trim();
    const patientDetailsPath = patientId
      ? `/patient/${encodeURIComponent(patientId)}`
      : "/";
    navigate("/calibration", {
      state: {
        exerciseConfig: {
          exerciseName: trimmedName,
          targetPoseName: `${trimmedName}_targetPose`,
          startPoseName: `${trimmedName}_startPose`,
          recordStartPose,
          patientId: patientId || null,
          returnPath: patientDetailsPath,
        },
      },
    });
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

  return (
    <>
      <Header>
        {patientName && (
          <h1 className={styles.contextTitle}>{patientName}</h1>
        )}
      </Header>
      <div className={styles.main}>
        <div className={styles.leftColumn}>
          <button className={styles.status}>
            <p className={styles.message}>
              <span
                className={`${styles.dot} ${
                  isRedStatus ? styles.redDot : styles.greenDot
                }`}
              >
                ●
              </span>
              {message}
            </p>
          </button>
          <div className={styles.box}>
            <p className={styles.stepTitle}>Exercise Name</p>
            <input
              className={styles.exerciseNameInput}
              value={exerciseName}
              onChange={(e) => setExerciseName(e.target.value)}
              placeholder="Type your new exercise name here"
            />
          </div>
          <div className={styles.box}>
            <p className={styles.stepTitle}>Key Binding</p>
            <p className={styles.description}>
              Select the keyboard key that will be automatically triggered when
              the recorded pose is detected
            </p>
            <button
              className={styles.btn}
              onClick={() => {
                setDetectedKey("");
                setDetectingKey(true);
                setMessage("Press any key...");
                setRedStatus(false);
              }}
              disabled={detectingKey}
            >
              {detectingKey
                ? "Detecting..."
                : detectedKey
                  ? `Detected Key: ${detectedKey}`
                  : "Click To Start Detecting Key"}
            </button>
          </div>

          <div className={styles.box}>
            <p className={styles.stepTitle}>Detection Area</p>
            <p className={styles.description}>
              Select connected joints that should be used when matching this
              exercise
            </p>
            <section className={styles.jointSelection}>
              <label
                className={`${styles.jointCheckbox} ${styles.fullBodyOption}`}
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
                    <details key={group.id} className={styles.jointDropdown}>
                      <summary className={styles.jointDropdownSummary}>
                        <label
                          className={styles.groupCheckbox}
                          // Doesn't open and close the dropdown when clicked
                          onClick={(event) => event.stopPropagation()}
                        >
                          <GroupCheckbox
                            checked={isGroupSelected(group.id)}
                            indeterminate={isGroupPartiallySelected(group.id)}
                            onChange={() => handleGroupChange(group.id)}
                          />

                          <span>{group.label}</span>
                        </label>

                        <span className={styles.dropdownArrow}>⌄</span>
                      </summary>

                      <div className={styles.jointCheckboxList}>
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
                              onChange={() => handleLandmarkChange(landmark.id)}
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
          </div>
        </div>
        <div className={styles.rightColumn}>
          <div className={styles.box}>
            <p className={styles.stepTitle}>Sensitivity Thresholds</p>

            <div className={styles.sliderBlock}>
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
            </div>

            <div className={styles.sliderBlock}>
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
            </div>
          </div>
          <div className={styles.box}>
            <p className={styles.stepTitle}>Calibration Poses</p>

            <p className={styles.description}>
              Every exercise requires a target pose. Optionally, you can record
              a start pose to improve detection accuracy. Once the target pose
              has been detected, it will not be detected again until the patient
              returns to the recorded start pose.
            </p>

            <label className={styles.poseOption}>
              <input
                type="checkbox"
                checked={recordStartPose}
                onChange={(e) => setRecordStartPose(e.target.checked)}
              />

              <span>Include Start Pose (Optional)</span>
            </label>

            <label className={styles.poseOption}>
              <input type="checkbox" checked disabled readOnly />

              <span>Target Pose (Required)</span>
            </label>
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
      </div>
      {showOverwriteModal && (
        <div
          className={styles.modalOverlay}
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              cancelOverwrite();
            }
          }}
        >
          <div
            className={styles.modal}
            role="dialog"
            aria-modal="true"
            aria-labelledby="overwriteModalTitle"
          >
            <h2 id="overwriteModalTitle" className={styles.modalTitle}>
              Exercise Already Exists
            </h2>

            <p className={styles.modalDescription}>
              An exercise named <strong>{exerciseName.trim()}</strong> already
              exists. Would you like to overwrite the existing exercise?
            </p>

            <div className={styles.modalActions}>
              <button
                type="button"
                className={styles.cancelButton}
                onClick={cancelOverwrite}
                disabled={checkingExerciseName}
              >
                Cancel
              </button>

              <button
                type="button"
                className={styles.overwriteButton}
                onClick={confirmOverwrite}
                disabled={checkingExerciseName}
              >
                Overwrite Exercise
              </button>
            </div>
          </div>
        </div>
      )}
    </>
  );
}

export default AddNewExercisePage;
