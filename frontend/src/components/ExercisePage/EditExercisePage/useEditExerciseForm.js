import { useEffect, useState } from "react";
import { useLocation, useNavigate } from "react-router";
import { MIN_MATCH_RATIO, TOLERANCE_DEG } from "../../../constants.jsx";
import {
  fetchExercises,
  fetchExercise,
  checkExerciseNameExists,
  patchExercise,
  createExercise,
} from "./exerciseApi.js";
import { calibrationImageUrl } from "../../../utils/media.js";
import { jointSelectionsMatch, jointsForApi } from "../../../utils/jointSelection.js";
import { useLandmarks } from "../../../hooks/useLandmarks.js";
import { useKeyCapture } from "../../../hooks/useKeyCapture.js";

/**
 * All state and business logic for the Edit Exercise page: loading the
 * target exercise, tracking edits, validating them, and saving or
 * redoing calibration. Keeping this out of the component means the JSX
 * file only has to worry about rendering and wiring up props.
 *
 *  - Changing the joint selection or pose options requires redoing
 *    calibration before the edit can be saved, since the recorded poses
 *    would no longer match.
 *  - Loads the exercise matching `exerciseNameFromUrl` if it exists among
 *    saved exercises, otherwise the most recently created one.
 *
 * @param {string|null} exerciseNameFromUrl - the `exercise` query param.
 */
export const useEditExerciseForm = (exerciseNameFromUrl) => {
  const navigate = useNavigate();
  const location = useLocation();
  const returnPath = location.state?.from || "/session";

  const landmarks = useLandmarks();
  const allLandmarkIds = landmarks.map((landmark) => landmark.id);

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
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [showCalibrationModal, setShowCalibrationModal] = useState(
    Boolean(location.state?.calibrationComplete),
  );

  // Joints changed => must redo calibration before a normal save.
  const jointSelectionChanged = !jointSelectionsMatch(
    selectedJoints,
    savedSelectedJoints,
    allLandmarkIds,
  );
  const hasRecordedStartPose = Boolean(startPoseImageUrl);
  const startPoseOptionChanged = includeStartPose !== hasRecordedStartPose;
  const formDisabled = !savedExerciseName;
  const actionsDisabled = formDisabled || loading || saving;

  const { detecting: detectingKey, startDetecting: startDetectingKey } =
    useKeyCapture({
      onCapture: (key) => {
        setKeystroke(key);
        setMessage("");
      },
      onUnsupported: (rawKey) => setMessage(`Unsupported key: ${rawKey}`),
    });

  /**
   * Populates all form state from a full exercise object returned by the API.
   * Also syncs `savedSelectedJoints` so change-detection has a fresh baseline.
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

  /**
   * Loads the exercise to edit: `preferredName` if it exists among saved
   * exercises, otherwise the most recently created one.
   */
  const loadExercise = async (preferredName) => {
    setLoading(true);
    setMessage("");

    try {
      const exercises = await fetchExercises();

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

      const exercise = await fetchExercise(nameToLoad);
      fillFormFromExercise(exercise);
    } catch (error) {
      setMessage(error.message || "Could not load exercise.");
    } finally {
      setLoading(false);
    }
  };

  // Re-load whenever the target exercise (via URL) or navigation changes.
  useEffect(() => {
    // Deferred via queueMicrotask so this runs after the current render
    // commits, avoiding state updates that race with navigation.
    queueMicrotask(() => {
      loadExercise(exerciseNameFromUrl);
    });
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [exerciseNameFromUrl, location.key]);

  // Drop the one-shot "calibration complete" flag from location state so
  // a page refresh or back-navigation doesn't reopen the success modal.
  useEffect(() => {
    if (!location.state?.calibrationComplete) return;
    navigate(`${location.pathname}${location.search}`, {
      replace: true,
      state: { from: location.state?.from || "/session" },
    });
  }, [location.pathname, location.search, location.state, navigate]);

  /**
   * Validates the current form state.
   * @param {{ requireUnchangedCalibrationOptions: boolean }} options - when
   *   true, also blocks the save if joint selection or the start-pose option
   *   changed since the last saved calibration (those require a redo first).
   * @returns {string|null} an error message, or null if the form looks fine.
   */
  const getValidationError = ({ requireUnchangedCalibrationOptions }) => {
    if (!savedExerciseName) return "No exercise to save.";
    if (!exerciseName.trim()) return "Please enter an exercise name.";
    if (!keystroke) return "Please assign a key.";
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
   * Builds the JSON body shared by the PATCH/POST exercise requests.
   * @param {{ includeJoints?: boolean }} options - whether to include the
   *   (possibly large) selected_landmarks field.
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
   * Saves edits in place (no recalibration). Blocked if joint selection or
   * the start-pose option changed, since the recorded poses would then be
   * out of sync with the form.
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
      // Only check for name collisions if the name actually changed.
      if (trimmedName !== savedExerciseName) {
        if (await checkExerciseNameExists(trimmedName)) {
          setMessage("An exercise with this name already exists.");
          return;
        }
      }

      const data = await patchExercise(savedExerciseName, {
        new_name: trimmedName,
        ...buildExercisePayload({ includeJoints: true }),
      });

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
        if (await checkExerciseNameExists(trimmedName)) {
          setMessage("An exercise with this name already exists.");
          return;
        }

        const renameData = await patchExercise(savedExerciseName, {
          new_name: trimmedName,
          ...buildExercisePayload(),
        });

        currentName = renameData.name;
        setSavedExerciseName(currentName);
      }

      // Save the other fields now (if joints didn't change) so they stick
      // even if the user backs out of calibration.
      if (!jointSelectionChanged) {
        await patchExercise(currentName, buildExercisePayload());
      }

      // Calibration records onto a draft — always create one before navigating
      // or the capture endpoints 404.
      await createExercise({
        name: currentName,
        ...buildExercisePayload({ includeJoints: true }),
        enabled,
        overwrite: true,
      });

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

  /** Toggles the "Full Body" checkbox. */
  const setFullBodySelected = (checked) => {
    setSelectedJoints(checked ? null : []);
  };

  /** @returns {boolean} true if the joint is selected (or full body is). */
  const isJointSelected = (jointId) => {
    if (selectedJoints === null) return true;
    return selectedJoints.includes(jointId);
  };

  /** @returns {number} how many joints in this group are currently selected. */
  const countSelectedJointsInGroup = (group) => {
    if (selectedJoints === null) return group.joints.length;
    return group.joints.filter((joint) => selectedJoints.includes(joint.id))
      .length;
  };

  /** @returns {boolean} true if every joint in the group is selected. */
  const isWholeGroupSelected = (group) => {
    if (selectedJoints === null) return true;
    return (
      group.joints.length > 0 &&
      group.joints.every((joint) => selectedJoints.includes(joint.id))
    );
  };

  /** Toggles a single joint on/off. */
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

  /** Toggles every joint within a detection group on/off together. */
  const toggleWholeGroup = (group) => {
    const groupJointIds = group.joints.map((joint) => joint.id);

    setSelectedJoints((current) => {
      // Leaving full body: select everything except this group.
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

  return {
    // data
    navigate,
    returnPath,
    landmarks,
    exerciseName,
    setExerciseName,
    keystroke,
    toleranceDeg,
    setToleranceDeg,
    minMatchRatio,
    setMinMatchRatio,
    holdDurationSeconds,
    setHoldDurationSeconds,
    includeStartPose,
    setIncludeStartPose,
    startPoseImageUrl,
    targetPoseImageUrl,
    selectedJoints,
    message,
    setMessage,
    loading,
    showCalibrationModal,
    setShowCalibrationModal,
    formDisabled,
    actionsDisabled,
    // key capture
    detectingKey,
    startDetectingKey,
    // handlers
    handleSaveEdits,
    handleRedoCalibration,
    setFullBodySelected,
    isJointSelected,
    countSelectedJointsInGroup,
    isWholeGroupSelected,
    toggleJoint,
    toggleWholeGroup,
  };
};
