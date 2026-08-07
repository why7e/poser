import { useEffect, useState } from "react";
import { useLocation, useNavigate, useSearchParams } from "react-router";
import Header from "../Header.jsx";
import { toPynputKey, formatKeyDisplay } from "../../utils/pynputKey.js";
import {
  BACKEND_PORT,
  MIN_MATCH_RATIO,
  TOLERANCE_DEG,
} from "../../constants.jsx";
import saveExercisesIcon from "../public/saveExercisesIcon.png";
import backIcon from "../public/back-icon.png";
import usePatientName from "../Hooks/usePatientName.js";
import styles from "../styles/EditExercisePage.module.css";
import modalStyles from "../styles/Modal.module.css";

const API_BASE = `http://localhost:${BACKEND_PORT}`;

// Metadata for the four detection-area groups shown in the UI. Landmarks
// (joints) loaded from the backend get bucketed into these groups by their
// `group` field.
const DETECTION_GROUP_META = [
  { id: "left_upper", label: "Upper Left Limb" },
  { id: "right_upper", label: "Upper Right Limb" },
  { id: "left_lower", label: "Lower Left Limb" },
  { id: "right_lower", label: "Lower Right Limb" },
];

/**
 * Builds a displayable image URL for a calibration pose image
 * Appends a `?v=<timestamp>` cache-busting param so the browser always
 * fetches the freshest image after recalibration
 * @param {string} imagePath - backend-relative image path, or falsy
 * @returns {string} full image URL, or "" if no path was given
 */
const calibrationImageUrl = (imagePath) => {
  if (!imagePath) return "";

  // Backend paths may or may not have a leading slash; normalize it away
  // before prefixing with API_BASE to avoid a double slash.
  const path = imagePath.startsWith("/") ? imagePath.slice(1) : imagePath;
  return `${API_BASE}/${path}?v=${Date.now()}`;
};

/**
 * Compares two joint selections for equality. `null` represents "full body"
 * (i.e. every landmark id), so it's expanded before comparing
 * @param {number[]|null} a
 * @param {number[]|null} b
 * @param {number[]} allLandmarkIds - full list of ids, used to expand `null`
 * @returns {boolean} true if the two selections contain the same ids
 */
const jointSelectionsMatch = (a, b, allLandmarkIds) => {
  // Normalise each side into a sorted array so we can compare positionally
  const asSortedList = (joints) => {
    if (joints === null) {
      return [...allLandmarkIds].sort((x, y) => x - y);
    }
    return [...joints].sort((x, y) => x - y);
  };

  const left = asSortedList(a);
  const right = asSortedList(b);
  if (left.length !== right.length) return false;
  return left.every((id, index) => id === right[index]);
};

/**
 * Converts the in-memory joint selection into the shape the API expects:
 * `null` for "full body", otherwise the explicit list of joint ids.
 * @param {number[]|null} selectedJoints
 * @param {number[]} allLandmarkIds
 * @returns {number[]|null}
 */
const jointsForApi = (selectedJoints, allLandmarkIds) => {
  if (selectedJoints === null) return null;

  // Even if the user explicitly selected every joint (rather than toggling
  // "Full Body"), normalize that to null so the backend treats it the same.
  if (
    allLandmarkIds.length > 0 &&
    jointSelectionsMatch(selectedJoints, null, allLandmarkIds)
  ) {
    return null;
  }
  return selectedJoints;
};

/**
 * EditExercisePage: edit form for an existing exercise's name, key binding,
 * detection area, sensitivity thresholds, and pose options.
 *  - Changing the joint selection or pose options requires redoing calibration
 *    before the edit can be saved, since the recorded poses would no longer match.
 *  - Reads the target exercise from the `pose` query param, defaulting to the
 *    most recently created exercise if it's absent or doesn't match.
 */
const EditExercisePage = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const [searchParams] = useSearchParams();

  const exerciseNameFromUrl = searchParams.get("exercise");
  const returnPath = location.state?.from || "/session";
  const patientName = usePatientName();

  // savedExerciseName = what's on the server, exerciseName = text field value.
  const [savedExerciseName, setSavedExerciseName] = useState("");
  const [exerciseName, setExerciseName] = useState("");
  const [keystroke, setKeystroke] = useState("");
  const [toleranceDeg, setToleranceDeg] = useState(TOLERANCE_DEG);
  const [minMatchRatio, setMinMatchRatio] = useState(MIN_MATCH_RATIO);
  const [holdDurationSeconds, setHoldDurationSeconds] = useState(0);
  const [enabled, setEnabled] = useState(true);
  const [includeStartPose, setIncludeStartPose] = useState(false);
  const [startPoseImageUrl, setStartPoseImageUrl] = useState("");
  const [targetPoseImageUrl, setTargetPoseImageUrl] = useState("");
  // null = full body (same convention as the Add Exercise page).
  const [selectedJoints, setSelectedJoints] = useState(null);
  const [savedSelectedJoints, setSavedSelectedJoints] = useState(null);
  const [landmarks, setLandmarks] = useState([]);
  const [message, setMessage] = useState("");
  const [detectingKey, setDetectingKey] = useState(false);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [showCalibrationModal, setShowCalibrationModal] = useState(
    Boolean(location.state?.calibrationComplete),
  );

  const allLandmarkIds = landmarks.map((landmark) => landmark.id);

  // Joints changed => must redo calibration before a normal save.
  const jointSelectionChanged = !jointSelectionsMatch(
    selectedJoints,
    savedSelectedJoints,
    allLandmarkIds,
  );

  const hasRecordedStartPose = Boolean(startPoseImageUrl);
  const startPoseOptionChanged = includeStartPose !== hasRecordedStartPose;

  // Group the landmarks list into the four detection-area cards
  const detectionGroups = DETECTION_GROUP_META.map((group) => ({
    ...group,
    joints: landmarks
      .filter((landmark) => landmark.group === group.id)
      .map((landmark) => ({
        id: landmark.id,
        label: landmark.label,
      })),
  }));

  // Helps derive CSS custom-property values for the slider fill bars
  const toleranceFill = `${(toleranceDeg / 45) * 100}%`;
  const ratioFill = `${((minMatchRatio - 0.5) / 0.5) * 100}%`;
  const holdDurationFill = `${(holdDurationSeconds / 10) * 100}%`;
  const formDisabled = !savedExerciseName;
  const actionsDisabled = formDisabled || loading || saving;

  /**
   * Populates all form state from a full exercise object returned by the API.
   * Also syncs `savedSelectedJoints` so change-detection has a fresh baseline
   * @param {object} exercise
   */
  const fillFormFromExercise = (exercise) => {
    const loadedJoints =
      exercise.selected_landmarks === undefined
        ? null
        : exercise.selected_landmarks;

    setSavedExerciseName(exercise.name);
    setExerciseName(exercise.name);
    setKeystroke(exercise.keystroke ?? "");
    setToleranceDeg(exercise.tolerance_deg ?? TOLERANCE_DEG);
    setMinMatchRatio(exercise.min_match_ratio ?? MIN_MATCH_RATIO);
    setHoldDurationSeconds(exercise.hold_duration_seconds ?? 0);
    setEnabled(exercise.enabled ?? true);
    setIncludeStartPose(exercise.start_pose != null);
    setStartPoseImageUrl(calibrationImageUrl(exercise.start_pose?.image));
    setTargetPoseImageUrl(calibrationImageUrl(exercise.target_pose?.image));
    setSelectedJoints(loadedJoints);
    setSavedSelectedJoints(loadedJoints);
  };

  // Load the list of trackable joints/landmarks once, on mount
  useEffect(() => {
    const loadLandmarks = async () => {
      try {
        const response = await fetch(`${API_BASE}/landmarks`);
        if (!response.ok) {
          throw new Error("Failed to load joints.");
        }
        const data = await response.json();
        setLandmarks(data.landmarks ?? []);
      } catch (error) {
        console.error("Failed to load landmarks:", error);
      }
    };

    loadLandmarks();
  }, []);

  // Re-load whenever the target exercise (via URL) or navigation changes
  useEffect(() => {
    // Deferred via queueMicrotask so this runs after the current render
    // commits, avoiding state updates that race with navigation
    queueMicrotask(() => {
      loadExercise(exerciseNameFromUrl);
    });
  }, [exerciseNameFromUrl, location.key]);

  // Drop the one-shot "calibration complete" flag from location state so
  // a page refresh or back-navigation doesn't reopen the success modal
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
      // Ignore keystrokes typed into text inputs (e.g. the name field).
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

  /**
   * Loads the exercise to edit: the one matching `preferredName` (the `pose`
   * query param) if it exists among saved exercises, otherwise the most
   * recently created one. Populates all form state from the result
   * @param {string|null} preferredName - exercise name to prefer, if valid
   */
  const loadExercise = async (preferredName) => {
    setLoading(true);
    setMessage("");

    try {
      const listResponse = await fetch(`${API_BASE}/exercises`);
      const listData = await listResponse.json();
      const exercises = listData.exercises ?? [];

      if (exercises.length === 0) {
        setMessage("No saved exercise yet. Complete calibration first.");
        return;
      }

      // Use the URL name if it exists, otherwise open the last exercise.
      const nameIsKnown =
        preferredName && exercises.some((item) => item.name === preferredName);
      const nameToLoad = nameIsKnown
        ? preferredName
        : exercises[exercises.length - 1].name;

      const detailResponse = await fetch(
        `${API_BASE}/exercises/${encodeURIComponent(nameToLoad)}`,
      );
      const exercise = await detailResponse.json();

      if (!detailResponse.ok) {
        throw new Error(exercise.detail || "Could not load exercise.");
      }

      fillFormFromExercise(exercise);
    } catch (error) {
      setMessage(error.message || "Could not load exercise.");
    } finally {
      setLoading(false);
    }
  };

  /**
   * Validates the current form state
   * @param {{ requireUnchangedCalibrationOptions: boolean }} options - when
   *   true, also blocks the save if joint selection or the start-pose option
   *   changed since the last saved calibration (those require a redo first)
   * @returns {string|null} an error message, or null if the form looks fine
   */
  const getValidationError = ({ requireUnchangedCalibrationOptions }) => {
    if (!savedExerciseName) {
      return "No exercise to save.";
    }
    if (!exerciseName.trim()) {
      return "Please enter an exercise name.";
    }
    if (!keystroke) {
      return "Please assign a key.";
    }
    if (selectedJoints !== null && selectedJoints.length < 2) {
      return "Please select at least two joints.";
    }

    // Changing joints / start-pose option needs a recalibration before save.
    if (requireUnchangedCalibrationOptions) {
      if (jointSelectionChanged) {
        return "Joint selection changed. Redo Calibration to re-record poses before saving.";
      }
      if (startPoseOptionChanged) {
        return "Start pose option changed. Redo Calibration to update poses before saving.";
      }
    }

    return null;
  };

  /**
   * Builds the JSON body shared by the PATCH/POST exercise requests
   * @param {{ includeJoints?: boolean }} options - whether to include the
   *   (possibly large) selected_landmarks field
   */
  const buildExercisePayload = ({ includeJoints = false } = {}) => {
    const payload = {
      keystroke: keystroke || null,
      tolerance_deg: toleranceDeg,
      min_match_ratio: minMatchRatio,
      hold_duration_seconds: holdDurationSeconds,
    };

    if (includeJoints) {
      payload.selected_landmarks = jointsForApi(selectedJoints, allLandmarkIds);
    }

    return payload;
  };

  /**
   * Checks with the backend whether an exercise name is already taken
   * @param {string} name
   * @returns {Promise<boolean>}
   */
  const exerciseNameAlreadyExists = async (name) => {
    const response = await fetch(
      `${API_BASE}/exercises/exists?name=${encodeURIComponent(name)}`,
    );
    const data = await response.json();

    if (!response.ok) {
      throw new Error(
        data.detail || data.error || "Could not check exercise name.",
      );
    }

    return Boolean(data.exists);
  };

  /**
   * Saves edits in place (no recalibration). Blocked if joint selection or
   * the start-pose option changed, since the recorded poses would then be
   * out of sync with the form
   */
  const handleSaveEdits = async () => {
    const validationError = getValidationError({
      requireUnchangedCalibrationOptions: true,
    });
    if (validationError) {
      setMessage(validationError);
      return;
    }

    const trimmedName = exerciseName.trim();
    setSaving(true);
    setMessage("");

    try {
      // Only check for name collisions if the name actually changed
      if (trimmedName !== savedExerciseName) {
        if (await exerciseNameAlreadyExists(trimmedName)) {
          setMessage("An exercise with this name already exists.");
          return;
        }
      }

      const response = await fetch(
        `${API_BASE}/exercises/${encodeURIComponent(savedExerciseName)}`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            new_name: trimmedName,
            ...buildExercisePayload({ includeJoints: true }),
          }),
        },
      );

      const data = await response.json();
      if (!response.ok) {
        setMessage(data.detail || "Save failed.");
        return;
      }

      fillFormFromExercise(data);
      navigate(returnPath);
    } catch (error) {
      setMessage(error.message || "Save failed.");
    } finally {
      setSaving(false);
    }
  };

  /**
   * Renames/updates the exercise as needed, then kicks off a fresh
   * calibration flow (start/target pose recapture) and navigates there.
   */
  const handleRedoCalibration = async () => {
    const validationError = getValidationError({
      requireUnchangedCalibrationOptions: false,
    });
    if (validationError) {
      setMessage(validationError);
      return;
    }

    const trimmedName = exerciseName.trim();
    setSaving(true);
    setMessage("");

    try {
      let currentName = savedExerciseName;

      // Rename first if the name field changed.
      if (trimmedName !== savedExerciseName) {
        if (await exerciseNameAlreadyExists(trimmedName)) {
          setMessage("An exercise with this name already exists.");
          return;
        }

        const renameResponse = await fetch(
          `${API_BASE}/exercises/${encodeURIComponent(savedExerciseName)}`,
          {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
              new_name: trimmedName,
              ...buildExercisePayload(),
            }),
          },
        );
        const renameData = await renameResponse.json();
        if (!renameResponse.ok) {
          throw new Error(renameData.detail || "Could not rename exercise.");
        }

        currentName = renameData.name;
        setSavedExerciseName(currentName);
      }

      // Save the other fields now (if joints didn't change) so they stick
      // even if the user backs out of calibration.
      if (!jointSelectionChanged) {
        const patchResponse = await fetch(
          `${API_BASE}/exercises/${encodeURIComponent(currentName)}`,
          {
            method: "PATCH",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify(buildExercisePayload()),
          },
        );
        const patchData = await patchResponse.json();
        if (!patchResponse.ok) {
          throw new Error(patchData.detail || "Could not update exercise.");
        }
      }

      // Calibration records onto a draft — always create one before navigating
      // or the capture endpoints 404.
      const createResponse = await fetch(`${API_BASE}/exercises`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          name: currentName,
          ...buildExercisePayload({ includeJoints: true }),
          enabled,
          overwrite: true,
        }),
      });
      const createData = await createResponse.json();
      if (!createResponse.ok) {
        throw new Error(createData.detail || "Could not start recalibration.");
      }

      navigate("/calibration", {
        state: {
          from: returnPath,
          returnToEditExercise: `/editExercise?exercise=${encodeURIComponent(currentName)}`,
          exerciseConfig: {
            exerciseName: currentName,
            recordStartPose: includeStartPose,
          },
        },
      });
    } catch (error) {
      setMessage(error.message || "Could not redo calibration.");
    } finally {
      setSaving(false);
    }
  };

  /**
   * Toggles the "Full Body" checkbox
   * @param {boolean} checked
   */
  const setFullBodySelected = (checked) => {
    setSelectedJoints(checked ? null : []);
  };

  /**
   * @param {number} jointId
   * @returns {boolean} true if the joint is currently selected (or full
   *   body is selected, which implies every joint)
   */
  const isJointSelected = (jointId) => {
    if (selectedJoints === null) return true;
    return selectedJoints.includes(jointId);
  };

  /**
   * @param {object} group - a detection group with a `joints` array
   * @returns {number} how many joints in this group are currently selected
   */
  const countSelectedJointsInGroup = (group) => {
    if (selectedJoints === null) return group.joints.length;
    return group.joints.filter((joint) => selectedJoints.includes(joint.id))
      .length;
  };

  /**
   * @param {object} group - a detection group with a `joints` array
   * @returns {boolean} true if every joint in the group is selected
   */
  const isWholeGroupSelected = (group) => {
    if (selectedJoints === null) return true;
    return (
      group.joints.length > 0 &&
      group.joints.every((joint) => selectedJoints.includes(joint.id))
    );
  };

  /**
   * Toggles a single joint on/off
   * @param {number} jointId
   */
  const toggleJoint = (jointId) => {
    setSelectedJoints((current) => {
      // Leaving full body: start with every joint except the one they clicked.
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
  };

  /**
   * Toggles every joint within a detection group on/off together
   * @param {object} group - a detection group with a `joints` array
   */
  const toggleWholeGroup = (group) => {
    const groupJointIds = group.joints.map((joint) => joint.id);

    setSelectedJoints((current) => {
      // Leaving full body: select everything except this group
      if (current === null) {
        const allIds = landmarks.map((landmark) => landmark.id);
        return allIds.filter((id) => !groupJointIds.includes(id));
      }

      const groupAlreadySelected = groupJointIds.every((id) =>
        current.includes(id),
      );
      if (groupAlreadySelected) {
        return current.filter((id) => !groupJointIds.includes(id));
      }
      return [...new Set([...current, ...groupJointIds])];
    });
  };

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
        {/* Loading / error / info banner, dismissible once loading finishes */}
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
          {/* Left: name, stacked calibration photos, pose options */}
          <div className={styles.leftColumn}>
            <section className={styles.box}>
              <h2 className={styles.boxTitle}>Exercise Name</h2>
              <input
                className={styles.fieldInput}
                type="text"
                value={exerciseName}
                onChange={(event) => setExerciseName(event.target.value)}
                disabled={formDisabled}
              />
            </section>

            <section className={styles.calibrationSection}>
              <h2 className={styles.boxTitle}>Current Calibration</h2>

              <div className={styles.poseStack}>
                {/* Start pose (optional) */}
                <div className={styles.poseColumn}>
                  <div
                    className={`${styles.poseFrame} ${
                      !startPoseImageUrl ? styles.poseFrameEmpty : ""
                    }`}
                    aria-label={
                      !startPoseImageUrl ? "Start pose not recorded" : undefined
                    }
                  >
                    {startPoseImageUrl ? (
                      <img
                        className={styles.poseImage}
                        src={startPoseImageUrl}
                        alt="Start pose"
                      />
                    ) : (
                      <span className={styles.posePlaceholderText}>
                        Not recorded
                      </span>
                    )}
                  </div>
                  <p className={styles.poseLabel}>Start Pose</p>
                </div>

                {/* Target pose (required) */}
                <div className={styles.poseColumn}>
                  <div
                    className={`${styles.poseFrame} ${
                      !targetPoseImageUrl ? styles.poseFrameEmpty : ""
                    }`}
                  >
                    {targetPoseImageUrl ? (
                      <img
                        className={styles.poseImage}
                        src={targetPoseImageUrl}
                        alt="Target pose"
                      />
                    ) : (
                      <span className={styles.posePlaceholderText}>
                        No image saved
                      </span>
                    )}
                  </div>
                  <p className={styles.poseLabel}>Target Pose</p>
                </div>
              </div>
            </section>

            <section className={styles.box}>
              <h2 className={styles.boxTitle}>Pose Options</h2>
              <label className={styles.poseOption}>
                <input
                  type="checkbox"
                  checked={includeStartPose}
                  onChange={(event) =>
                    setIncludeStartPose(event.target.checked)
                  }
                  disabled={formDisabled}
                />
                <span>Include Start Pose (Optional)</span>
              </label>
              {/* Target pose is always required, so this toggle is locked on */}
              <label
                className={`${styles.poseOption} ${styles.poseOptionLocked}`}
              >
                <input type="checkbox" checked disabled readOnly />
                <span>Target Pose (Required)</span>
              </label>
            </section>

            <button
              type="button"
              className={styles.backBtn}
              onClick={() => navigate(returnPath)}
              aria-label="Go back"
            >
              <img src={backIcon} alt="" />
            </button>
          </div>

          {/* Right: key binding, detection, sensitivity, action buttons */}
          <div className={styles.rightColumn}>
            <section className={styles.box}>
              <h2 className={styles.boxTitle}>Key Binding</h2>
              <button
                type="button"
                className={styles.fieldInput}
                onClick={() => setDetectingKey(true)}
                disabled={formDisabled}
              >
                {detectingKey
                  ? "Press a key..."
                  : formatKeyDisplay(keystroke) || "Click to set key"}
              </button>
            </section>

            <section className={styles.box}>
              <div className={styles.detectionTitleRow}>
                <h2 className={styles.boxTitle}>Detection Area</h2>
                <label className={styles.fullBodyOption}>
                  <input
                    type="checkbox"
                    checked={selectedJoints === null}
                    onChange={(event) =>
                      setFullBodySelected(event.target.checked)
                    }
                    disabled={formDisabled}
                  />
                  <span>Full Body</span>
                </label>
              </div>

              <div className={styles.detectionGrid}>
                {detectionGroups.map((group) => {
                  const selectedCount = countSelectedJointsInGroup(group);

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
                            checked={isWholeGroupSelected(group)}
                            onChange={() => toggleWholeGroup(group)}
                            disabled={formDisabled}
                          />
                          <span>Select All</span>
                        </label>
                        {group.joints.map((joint) => (
                          <label key={joint.id} className={styles.jointOption}>
                            <input
                              type="checkbox"
                              checked={isJointSelected(joint.id)}
                              onChange={() => toggleJoint(joint.id)}
                              disabled={formDisabled}
                            />
                            <span>{joint.label}</span>
                          </label>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </section>

            <section className={styles.box}>
              <h2 className={styles.boxTitle}>Sensitivity Thresholds</h2>

              <div className={styles.sensitivitySliders}>
                {/* Joint angle tolerance: 0-45 degrees */}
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
                    onChange={(event) =>
                      setToleranceDeg(Number(event.target.value))
                    }
                    disabled={formDisabled}
                    style={{ "--fill": toleranceFill }}
                  />
                  <div className={styles.sliderTicks}>
                    <span>±0°</span>
                    <span>±{toleranceDeg}°</span>
                    <span>±45°</span>
                  </div>
                </div>

                {/* Minimum match ratio: 50%-100% */}
                <div className={styles.sliderGroup}>
                  <p className={styles.sliderLabel}>Match Ratio</p>
                  <input
                    className={styles.slider}
                    type="range"
                    min="0.5"
                    max="1"
                    step="0.01"
                    value={minMatchRatio}
                    onChange={(event) =>
                      setMinMatchRatio(Number(event.target.value))
                    }
                    disabled={formDisabled}
                    style={{ "--fill": ratioFill }}
                  />
                  <div className={styles.sliderTicks}>
                    <span>50%</span>
                    <span>{Math.round(minMatchRatio * 100)}%</span>
                    <span>100%</span>
                  </div>
                </div>

                {/* Hold duration: 0-10 seconds */}
                <div className={styles.sliderGroup}>
                  <p className={styles.sliderLabel}>Hold Duration</p>
                  <input
                    className={styles.slider}
                    type="range"
                    min="0"
                    max="10"
                    step="0.5"
                    value={holdDurationSeconds}
                    onChange={(event) =>
                      setHoldDurationSeconds(Number(event.target.value))
                    }
                    disabled={formDisabled}
                    style={{ "--fill": holdDurationFill }}
                  />
                  <div className={styles.sliderTicks}>
                    <span>0s</span>
                    <span>{holdDurationSeconds}s</span>
                    <span>10s</span>
                  </div>
                </div>
              </div>
            </section>

            <div className={styles.actionButtons}>
              <button
                type="button"
                className={styles.launchBtn}
                onClick={handleRedoCalibration}
                disabled={actionsDisabled}
              >
                ↺ Redo Calibration
              </button>
              <button
                type="button"
                className={styles.saveBtn}
                onClick={handleSaveEdits}
                disabled={actionsDisabled}
              >
                <img
                  src={saveExercisesIcon}
                  alt=""
                  className={styles.saveIcon}
                />
                Save Edits
              </button>
            </div>
          </div>
        </div>
      </main>

      {/* One-shot success modal shown right after finishing calibration */}
      {showCalibrationModal && (
        <div
          className={modalStyles.modalOverlay}
          onMouseDown={(event) => {
            // Only close when the overlay itself (not the modal) is clicked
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
            <h2
              id="calibrationCompleteTitle"
              className={modalStyles.modalTitle}
            >
              Calibration Complete
            </h2>
            <p className={modalStyles.modalDescription}>
              Your start and target poses have been recorded successfully. You
              can keep editing this exercise, then click{" "}
              <strong>Save Edits</strong> when you are done.
            </p>
          </div>
        </div>
      )}
    </div>
  );
};

export default EditExercisePage;
