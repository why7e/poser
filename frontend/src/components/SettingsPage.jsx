import { useEffect, useState } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router";
import Header from "./Header.jsx";
import { toPynputKey, formatKeyDisplay } from "../utils/pynputKey.js";
import { BACKEND_PORT } from "../constants.jsx";
import saveExercisesIcon from "../public/saveExercisesIcon.png";
import styles from "../styles/SettingsPage.module.css";
import modalStyles from "../styles/Modal.module.css";
import backIcon from "../public/back-icon.png";
import usePatientName from "./shared/usePatientName.js";

const DETECTION_GROUP_META = [
  { id: "left_upper", label: "Upper Left Limb" },
  { id: "right_upper", label: "Upper Right Limb" },
  { id: "left_lower", label: "Lower Left Limb" },
  { id: "right_lower", label: "Lower Right Limb" },
];

/**
 * Function builds the URL for a saved pose image, adding a cache-busting query
 * param so the browser doesn't serve a stale image after recalibration.
 * @param {string} imagePath - backend-relative image path, or falsy.
 * @returns {string} full image URL, or "" if no path was given.
 */
const exerciseImageUrl = (imagePath) => {
  if (!imagePath) return "";
  const path = imagePath.startsWith("/") ? imagePath.slice(1) : imagePath;
  return `http://localhost:${BACKEND_PORT}/${path}?v=${Date.now()}`;
}

/** Function compares joint selections. null = full body (all landmark IDs). */
const jointsEqual = (a, b, allLandmarkIds) => {
  const resolve = (joints) => {
    if (joints === null) {
      return [...allLandmarkIds].sort((x, y) => x - y);
    }
    return [...joints].sort((x, y) => x - y);
  };

  const left = resolve(a);
  const right = resolve(b);
  if (left.length !== right.length) return false;
  return left.every((id, index) => id === right[index]);
}

/** API expects null for full body, otherwise a list of IDs. */
const landmarksPayload = (selectedJoints, allLandmarkIds) => {
  if (selectedJoints === null) return null;
  if (
    allLandmarkIds.length > 0 &&
    jointsEqual(selectedJoints, null, allLandmarkIds)
  ) {
    return null;
  }
  return selectedJoints;
}

/**
 * SettingsPage: edit form for an existing exercise's name, key binding,
 * detection area, sensitivity thresholds, and pose options
 *  - Changing the joint selection or pose options requires redoing calibration 
 *    before the edit can be saved, since the recorded poses would no longer match
 *  - Reads the target exercise from the `pose` query param, defaulting to the
 *    most recently created exercise if it's absent or doesn't match
 */
function SettingsPage() {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();
  const poseFromUrl = searchParams.get("pose");
  // Page that opened edit (Launch, patient details, etc.). Default to session.
  const returnTo = location.state?.from || "/session";
  const patientName = usePatientName();

  const [poseName, setPoseName] = useState("");
  const [exerciseName, setExerciseName] = useState("");
  const [keystroke, setKeystroke] = useState("");
  const [toleranceDeg, setToleranceDeg] = useState(20);
  const [minMatchRatio, setMinMatchRatio] = useState(0.85);
  const [enabled, setEnabled] = useState(true);
  const [hasStartPose, setHasStartPose] = useState(false);
  const [startImageUrl, setStartImageUrl] = useState("");
  const [targetImageUrl, setTargetImageUrl] = useState("");
  const [message, setMessage] = useState("");
  const [detectingKey, setDetectingKey] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [showCalibrationModal, setShowCalibrationModal] = useState(
    Boolean(location.state?.calibrationComplete),
  );
  // null = full body (all joints), same as Add New Exercise page
  const [selectedJoints, setSelectedJoints] = useState(null);
  const [originalSelectedJoints, setOriginalSelectedJoints] = useState(null);
  const [landmarks, setLandmarks] = useState([]);

  const allLandmarkIds = landmarks.map((landmark) => landmark.id);
  const jointsDirty = !jointsEqual(
    selectedJoints,
    originalSelectedJoints,
    allLandmarkIds,
  );
  const hasRecordedStartPose = Boolean(startImageUrl);
  const poseOptionsDirty = hasStartPose !== hasRecordedStartPose;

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
   * Function loads the exercise to edit: the one matching `exerciseHint` 
   * (the `pose` query param)
   *  - if it exists among saved exercises, otherwise the most recently created one
   *  - populates all form state from the result
   * @param {string|null} exerciseHint - exercise name to prefer, if valid.
   */
  const loadExercise = async (exerciseHint) => {
    setLoading(true);
    setMessage("");

    try {
      const listRes = await fetch(`http://localhost:${BACKEND_PORT}/exercises`);
      const listData = await listRes.json();
      const exercises = listData.exercises ?? [];

      if (exercises.length === 0) {
        setMessage("No saved exercise yet. Complete calibration first.");
        setLoading(false);
        return;
      }

      const matched =
        exerciseHint && exercises.some((e) => e.name === exerciseHint);
      const name = matched ? exerciseHint : exercises[exercises.length - 1].name;
      const detailRes = await fetch(
        `http://localhost:${BACKEND_PORT}/exercises/${encodeURIComponent(name)}`,
      );
      const exercise = await detailRes.json();

      if (!detailRes.ok) {
        throw new Error(exercise.detail || "Could not load exercise.");
      }

      const loadedJoints =
        exercise.selected_landmarks === undefined
          ? null
          : exercise.selected_landmarks;

      setPoseName(exercise.name);
      setExerciseName(exercise.name);
      setKeystroke(exercise.keystroke ?? "");
      setToleranceDeg(exercise.tolerance_deg ?? 20);
      setMinMatchRatio(exercise.min_match_ratio ?? 0.85);
      setEnabled(exercise.enabled ?? true);
      setHasStartPose(exercise.start_pose != null);
      setStartImageUrl(exerciseImageUrl(exercise.start_pose?.image));
      setTargetImageUrl(exerciseImageUrl(exercise.target_pose?.image));
      setSelectedJoints(loadedJoints);
      setOriginalSelectedJoints(loadedJoints);
    } catch (err) {
      setMessage(err.message || "Could not load settings.");
    } finally {
      setLoading(false);
    }
  }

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
      } catch (err) {
        console.error("Failed to load landmarks:", err);
      }
    }

    fetchLandmarks();
  }, []);

  // Re-load whenever the target exercise (via URL) or navigation changes
  useEffect(() => {
    queueMicrotask(() => {
      loadExercise(poseFromUrl);
    });
  }, [poseFromUrl, location.key]);

  // Drop the one-shot flag so refresh/back doesn't keep reopening the modal
  useEffect(() => {
    if (!location.state?.calibrationComplete) return;
    navigate(`${location.pathname}${location.search}`, {
      replace: true,
      state: { from: location.state?.from || "/session" },
    });
  }, [location.pathname, location.search, location.state, navigate]);

  // While detecting a key binding, listen for the next keydown and resolve
  // it to a pynput-compatible key name
  useEffect(() => {
    if (!detectingKey) return;

    const handleKeyDown = (event) => {
      if (event.target.tagName === "INPUT") return;

      const pynputKey = toPynputKey(event);
      if (!pynputKey) {
        setMessage(`Unsupported key: ${event.key}`);
        return;
      }

      setKeystroke(pynputKey);
      setDetectingKey(false);
      setMessage("");
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [detectingKey]);

  // Updates whether a start pose should be included for this exercise
  const handleStartPoseToggle = (checked) => {
    setHasStartPose(checked);
  }

  /**
   * Function validates and saves non-pose edits (name, key, thresholds, joints)
   * to the existing exercise. Blocked if the joint selection or pose options
   * have changed, since those require redoing calibration instead.
   */
  const handleSave = async () => {
    if (!poseName) {
      setMessage("No exercise to save.");
      return;
    }

    const trimmedName = exerciseName.trim();
    if (!trimmedName) {
      setMessage("Please enter an exercise name.");
      return;
    }

    if (!keystroke) {
      setMessage("Please assign a key.");
      return;
    }

    if (selectedJoints !== null && selectedJoints.length < 2) {
      setMessage("Please select at least two joints.");
      return;
    }

    if (jointsDirty) {
      setMessage(
        "Joint selection changed. Redo Calibration to re-record poses before saving.",
      );
      return;
    }

    if (poseOptionsDirty) {
      setMessage(
        "Pose options changed. Redo Calibration to update poses before saving.",
      );
      return;
    }

    setSaving(true);
    setMessage("");

    try {
      if (trimmedName !== poseName) {
        const existsRes = await fetch(
          `http://localhost:${BACKEND_PORT}/exercises/exists?name=${encodeURIComponent(
            trimmedName,
          )}`,
        );
        const existsData = await existsRes.json();
        if (!existsRes.ok) {
          throw new Error(
            existsData.detail ||
              existsData.error ||
              "Could not check exercise name.",
          );
        }
        if (existsData.exists) {
          setMessage("An exercise with this name already exists.");
          return;
        }
      }

      const res = await fetch(
        `http://localhost:${BACKEND_PORT}/exercises/${encodeURIComponent(poseName)}`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            new_name: trimmedName,
            keystroke: keystroke || null,
            tolerance_deg: toleranceDeg,
            min_match_ratio: minMatchRatio,
            selected_landmarks: landmarksPayload(
              selectedJoints,
              allLandmarkIds,
            ),
          }),
        },
      );

      const data = await res.json();
      if (!res.ok) {
        setMessage(data.detail || "Save failed.");
        return;
      }

      setPoseName(data.name);
      setExerciseName(data.name);
      setKeystroke(data.keystroke ?? "");
      setToleranceDeg(data.tolerance_deg);
      setMinMatchRatio(data.min_match_ratio);
      setEnabled(data.enabled ?? true);
      setHasStartPose(data.start_pose != null);
      setStartImageUrl(exerciseImageUrl(data.start_pose?.image));
      setTargetImageUrl(exerciseImageUrl(data.target_pose?.image));
      const savedJoints =
        data.selected_landmarks === undefined ? null : data.selected_landmarks;
      setSelectedJoints(savedJoints);
      setOriginalSelectedJoints(savedJoints);
      navigate(returnTo);
    } catch (err) {
      setMessage(err.message || "Save failed.");
    } finally {
      setSaving(false);
    }
  }

  /**
   * Function starts a full recalibration: renames the exercise if needed,
   * patches non-pose settings so they survive even if calibration is abandoned,
   * seeds a fresh calibration draft, and navigates to CalibrationPage to
   * re-record the poses
   */
  const handleRedoCalibration = async () => {
    if (!poseName) {
      setMessage("No exercise to calibrate.");
      return;
    }

    const trimmedName = exerciseName.trim();
    if (!trimmedName) {
      setMessage("Please enter an exercise name.");
      return;
    }

    if (!keystroke) {
      setMessage("Please assign a key.");
      return;
    }

    if (selectedJoints !== null && selectedJoints.length < 2) {
      setMessage("Please select at least two joints.");
      return;
    }

    setSaving(true);
    setMessage("");

    try {
      // Rename first if needed (without changing joints).
      let currentName = poseName;
      if (trimmedName !== poseName) {
        const existsRes = await fetch(
          `http://localhost:${BACKEND_PORT}/exercises/exists?name=${encodeURIComponent(
            trimmedName,
          )}`,
        );
        const existsData = await existsRes.json();
        if (!existsRes.ok) {
          throw new Error(
            existsData.detail ||
              existsData.error ||
              "Could not check exercise name.",
          );
        }
        if (existsData.exists) {
          setMessage("An exercise with this name already exists.");
          return;
        }

        const renameRes = await fetch(
          `http://localhost:${BACKEND_PORT}/exercises/${encodeURIComponent(poseName)}`,
          {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              new_name: trimmedName,
              keystroke: keystroke || null,
              tolerance_deg: toleranceDeg,
              min_match_ratio: minMatchRatio,
            }),
          },
        );
        const renameData = await renameRes.json();
        if (!renameRes.ok) {
          throw new Error(renameData.detail || "Could not rename exercise.");
        }
        currentName = renameData.name;
        setPoseName(currentName);
      }

      // A joint change rides on the overwrite draft below (which clears poses so
      // the new selection can apply). Other setting edits are patched onto the
      // saved exercise now so they survive even if calibration is abandoned.
      if (!jointsDirty) {
        const patchRes = await fetch(
          `http://localhost:${BACKEND_PORT}/exercises/${encodeURIComponent(currentName)}`,
          {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              keystroke: keystroke || null,
              tolerance_deg: toleranceDeg,
              min_match_ratio: minMatchRatio,
            }),
          },
        );
        const patchData = await patchRes.json();
        if (!patchRes.ok) {
          throw new Error(patchData.detail || "Could not update settings.");
        }
      }

      // Re-recording poses operates on a calibration draft, so seed one from the
      // current settings. Without this, capturing a pose 404s ("No calibration
      // draft exists") on the settings -> redo calibration path.
      const createRes = await fetch(
        `http://localhost:${BACKEND_PORT}/exercises`,
        {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            name: currentName,
            keystroke: keystroke || null,
            tolerance_deg: toleranceDeg,
            min_match_ratio: minMatchRatio,
            selected_landmarks: landmarksPayload(selectedJoints, allLandmarkIds),
            enabled,
            overwrite: true,
          }),
        },
      );
      const createData = await createRes.json();
      if (!createRes.ok) {
        throw new Error(createData.detail || "Could not start recalibration.");
      }

      navigate("/calibration", {
        state: {
          from: returnTo,
          returnToSettings: `/settings?pose=${encodeURIComponent(currentName)}`,
          exerciseConfig: {
            exerciseName: currentName,
            recordStartPose: hasStartPose,
          },
        },
      });
    } catch (err) {
      setMessage(err.message || "Could not redo calibration.");
    } finally {
      setSaving(false);
    }
  }

  const toleranceFill = `${(toleranceDeg / 45) * 100}%`;
  const ratioFill = `${((minMatchRatio - 0.5) / 0.5) * 100}%`;

  // Selects full body (all joints, represented as null) or clears selection
  const toggleFullBody = (checked) => {
    if (checked) {
      setSelectedJoints(null);
    } else {
      setSelectedJoints([]);
    }
  }

  // Returns whether a given joint id is currently selected
  const isJointSelected = (jointId) => {
    if (selectedJoints === null) return true;
    return selectedJoints.includes(jointId);
  }

  // Returns how many joints within a detection group are selected
  const getGroupSelectedCount = (group) => {
    if (selectedJoints === null) return group.joints.length;
    return group.joints.filter((joint) => selectedJoints.includes(joint.id))
      .length;
  }

  // Returns whether every joint within a detection group is selected
  const isGroupFullySelected = (group) => {
    if (selectedJoints === null) return true;
    return (
      group.joints.length > 0 &&
      group.joints.every((joint) => selectedJoints.includes(joint.id))
    );
  }

  // Toggles a single joint's selection on or off
  const toggleJoint = (jointId) => {
    setSelectedJoints((current) => {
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

  // Selects or deselects every joint within a detection group at once
  const toggleGroupSelectAll = (group) => {
    const jointIds = group.joints.map((joint) => joint.id);
    setSelectedJoints((current) => {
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
        {patientName && exerciseName && (
          <h1 className={styles.contextTitle}>
            {patientName} <span aria-hidden="true">|</span> {exerciseName}
          </h1>
        )}
      </Header>

      <main className={styles.main}>
        {(loading || message) && (
          <div className={styles.messagePopup} role="status">
            <div className={styles.messageRow}>
              <span className={styles.messageText}>
                {loading ? "Loading..." : message}
              </span>
              {message && !loading && (
                <button
                  type="button"
                  className={styles.messageClose}
                  onClick={() => setMessage("")}
                  aria-label="Dismiss message"
                >
                  ×
                </button>
              )}
            </div>
          </div>
        )}

        <div className={styles.columns}>
          <div className={`${styles.box} ${styles.topLeftBox}`}>
            <h2 className={styles.boxTitle}>Exercise Name</h2>
            <input
              className={styles.fieldInput}
              type="text"
              value={exerciseName}
              onChange={(e) => setExerciseName(e.target.value)}
              disabled={!poseName}
            />
          </div>

          <div className={`${styles.box} ${styles.topRightBox}`}>
            <h2 className={styles.boxTitle}>Key Binding</h2>
            <button
              type="button"
              className={styles.fieldInput}
              onClick={() => setDetectingKey(true)}
              disabled={!poseName}
            >
              {detectingKey
                ? "Press a key..."
                : formatKeyDisplay(keystroke) || "Click to set key"}
            </button>
          </div>

          <div className={styles.leftLower}>
            <div className={styles.calibrationSection}>
              <h2 className={styles.boxTitle}>Current Calibration</h2>

              <div className={styles.poseStack}>
                <div className={styles.poseColumn}>
                  <div
                    className={`${styles.poseFrame} ${
                      !startImageUrl ? styles.poseFrameEmpty : ""
                    }`}
                    aria-label={!startImageUrl ? "Start pose not recorded" : undefined}
                  >
                    {startImageUrl ? (
                      <img
                        className={styles.poseImage}
                        src={startImageUrl}
                        alt="Start pose"
                      />
                    ) : (
                      <span className={styles.posePlaceholderText}>Not recorded</span>
                    )}
                  </div>
                  <p className={styles.poseLabel}>Start Pose</p>
                </div>

                <div className={styles.poseColumn}>
                  <div
                    className={`${styles.poseFrame} ${
                      !targetImageUrl ? styles.poseFrameEmpty : ""
                    }`}
                  >
                    {targetImageUrl ? (
                      <img
                        className={styles.poseImage}
                        src={targetImageUrl}
                        alt="Target pose"
                      />
                    ) : (
                      <span className={styles.posePlaceholderText}>No image saved</span>
                    )}
                  </div>
                  <p className={styles.poseLabel}>Target Pose</p>
                </div>
              </div>
            </div>

            <div className={`${styles.box} ${styles.poseOptionsBox}`}>
              <h2 className={styles.boxTitle}>Pose Options</h2>
              <label className={styles.poseOption}>
                <input
                  type="checkbox"
                  checked={hasStartPose}
                  onChange={(e) => handleStartPoseToggle(e.target.checked)}
                  disabled={!poseName}
                />
                <span>Include Start Pose (Optional)</span>
              </label>
              <label className={`${styles.poseOption} ${styles.poseOptionLocked}`}>
                <input type="checkbox" checked disabled readOnly />
                <span>Target Pose (Required)</span>
              </label>
            </div>
          </div>

          <div className={styles.rightLower}>
            <div className={`${styles.box} ${styles.detectionBox}`}>
              <div className={styles.detectionTitleRow}>
                <h2 className={styles.boxTitle}>Detection Area</h2>
                <label className={styles.fullBodyOption}>
                  <input
                    type="checkbox"
                    checked={selectedJoints === null}
                    onChange={(e) => toggleFullBody(e.target.checked)}
                    disabled={!poseName}
                  />
                  <span>Full Body</span>
                </label>
              </div>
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
                            disabled={!poseName}
                          />
                          <span>Select All</span>
                        </label>
                        {group.joints.map((joint) => (
                          <label key={joint.id} className={styles.jointOption}>
                            <input
                              type="checkbox"
                              checked={isJointSelected(joint.id)}
                              onChange={() => toggleJoint(joint.id)}
                              disabled={!poseName}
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

            <div className={`${styles.box} ${styles.sensitivityBox}`}>
              <h2 className={styles.boxTitle}>Sensitivity Thresholds</h2>

              <div className={styles.sensitivitySliders}>
                <div className={styles.sliderBlock}>
                  <div className={styles.sliderGroup}>
                    <p className={styles.sliderLabel}>Joint Angle Tolerance Ranges</p>
                    <input
                      className={styles.slider}
                      type="range"
                      min="0"
                      max="45"
                      value={toleranceDeg}
                      onChange={(e) => setToleranceDeg(Number(e.target.value))}
                      disabled={!poseName}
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
                      disabled={!poseName}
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
            </div>

            <div className={styles.actionButtons}>
              <button
                type="button"
                className={styles.launchBtn}
                onClick={handleRedoCalibration}
                disabled={!poseName || loading || saving}
              >
                ↺ Redo Calibration
              </button>
              <button
                type="button"
                className={styles.saveBtn}
                onClick={handleSave}
                disabled={!poseName || loading || saving}
              >
                <img src={saveExercisesIcon} alt="" className={styles.saveIcon} />
                Save Edits
              </button>
            </div>
          </div>
        </div>
      </main>

      <button
        type="button"
        className={styles.backButton}
        onClick={() => navigate(returnTo)}
        aria-label="Back"
      >
        <img src={backIcon} alt="" />
      </button>

      {showCalibrationModal && (
        <div
          className={modalStyles.modalOverlay}
          onMouseDown={(event) => {
            if (event.target === event.currentTarget) {
              setShowCalibrationModal(false);
            }
          }}
        >
          <div
            className={modalStyles.modal}
            role="dialog"
            aria-modal="true"
            aria-labelledby="calibrationCompleteTitle"
          >
            <button
              type="button"
              className={modalStyles.modalClose}
              onClick={() => setShowCalibrationModal(false)}
              aria-label="Close"
            >
              ×
            </button>
            <h2 id="calibrationCompleteTitle" className={modalStyles.modalTitle}>
              Calibration Complete
            </h2>
            <p className={modalStyles.modalDescription}>
              Your poses have been recorded successfully. You can continue
              editing this exercise, then click <strong>Save Edits</strong> when
              you are finished.
            </p>
          </div>
        </div>
      )}
    </div>
  );
}

export default SettingsPage;
