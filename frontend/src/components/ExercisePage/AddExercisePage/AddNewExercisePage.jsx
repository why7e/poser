import { useState } from "react";
import { useNavigate, useParams } from "react-router";
import styles from "../../../styles/AddNewExercisePage.module.css";
import modalStyles from "../../../styles/Modal.module.css";
import Header from "../../Header.jsx";
import DetectionAreaSection from "../DetectionArea.jsx";
import SensitivitySliders from "../SensitivitySliders.jsx";
import { formatKeyDisplay } from "../../../utils/pynputKey.js";
import { MIN_MATCH_RATIO, TOLERANCE_DEG } from "../../../constants.jsx";
import { useKeyCapture } from "../../../hooks/useKeyCapture.js";
import { useLandmarks } from "../../../hooks/useLandmarks.js";
import { useJointSelection } from "../../../hooks/useJointSelection.js";
import { groupLandmarksByDetectionArea } from "../../../utils/jointSelection.js";
import { createExercise, checkExerciseNameExists } from "../exerciseApi.js";
import usePatientName from "../../../hooks/usePatientName.js";
import backIcon from "../../../public/back-icon.png";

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
  const [detectedKey, setDetectedKey] = useState("");
  const [message, setMessage] = useState("");
  const [showOverwriteModal, setShowOverwriteModal] = useState(false);
  const [checkingExerciseName, setCheckingExerciseName] = useState(false);

  const [toleranceDeg, setToleranceDeg] = useState(TOLERANCE_DEG);
  const [minMatchRatio, setMinMatchRatio] = useState(MIN_MATCH_RATIO);
  const [holdDurationSeconds, setHoldDurationSeconds] = useState(0);

  const [recordStartPose, setRecordStartPose] = useState(true);
  // const [selectedLandmarks, setSelectedLandmarks] = useState(null);

  const landmarks = useLandmarks();
  const {
    selectedJoints,
    setFullBodySelected,
    isJointSelected,
    countSelectedJointsInGroup,
    isWholeGroupSelected,
    toggleJoint,
    toggleWholeGroup,
  } = useJointSelection(landmarks);

  const { detecting: detectingKey, startDetecting } = useKeyCapture({
    onCapture: (key) => {
      setDetectedKey(key);
      setMessage("");
    },
    onUnsupported: (key) => {
      setMessage(`Unsupported key: ${key}`);
    },
  });

  const detectionGroups = groupLandmarksByDetectionArea(landmarks);

  /**
   * Function creates the exercise record on the backend (as a not-yet-enabled 
   * draft to be filled in with poses during calibration)
   * @param {boolean} overwrite - if true, replaces an existing exercise with
   *   the same name instead of failing.
   */
  const buildExercisePayload = (overwrite) => ({
    name: exerciseName.trim(),
    keystroke: detectedKey,
    tolerance_deg: toleranceDeg,
    min_match_ratio: minMatchRatio,
    hold_duration_seconds: holdDurationSeconds,
    selected_landmarks: selectedJoints,
    enabled: false,
    overwrite,
  });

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

    if (selectedJoints !== null && selectedJoints.length < 2) {
      setMessage("Please select at least two joints.");
      return;
    }

    try {
      setCheckingExerciseName(true);
      setMessage("Checking exercise name...");

      const exerciseExists = await checkExerciseNameExists(
        trimmedName,
        patientId ? patientExercisePath : undefined,
      );

      if (exerciseExists) {
        setShowOverwriteModal(true);
        setMessage("");
        return;
      }

      await createExercise(buildExercisePayload(false), patientExercisePath);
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

      await createExercise(buildExercisePayload(true), patientExercisePath);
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

            <DetectionAreaSection
              groups={detectionGroups}
              selectedJoints={selectedJoints}
              disabled={detectingKey || checkingExerciseName}
              description={
                `Select connected joints that should be used when matching this 
                exercise`
              }
              onFullBodyChange={setFullBodySelected}
              isJointSelected={isJointSelected}
              countSelectedJointsInGroup={countSelectedJointsInGroup}
              isWholeGroupSelected={isWholeGroupSelected}
              onToggleJoint={toggleJoint}
              onToggleGroup={toggleWholeGroup}
            />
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
                  setMessage("");
                  startDetecting();
                }}
                disabled={detectingKey || checkingExerciseName}
              >
                {detectingKey
                  ? "Press a key..."
                  : formatKeyDisplay(detectedKey) || "Click to set key"}
              </button>
            </div>

            <SensitivitySliders
              toleranceDeg={toleranceDeg}
              onToleranceChange={setToleranceDeg}
              minMatchRatio={minMatchRatio}
              onMinMatchRatioChange={setMinMatchRatio}
              holdDurationSeconds={holdDurationSeconds}
              onHoldDurationChange={setHoldDurationSeconds}
              disabled={detectingKey || checkingExerciseName}
            />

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
