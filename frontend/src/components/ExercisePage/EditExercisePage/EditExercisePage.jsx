
import { useSearchParams } from "react-router";
import Header from "../../Header.jsx";
import styles from "../../../styles/EditExercisePage.module.css";
import { useEditExerciseForm } from "./useEditExerciseForm.js";
import DetectionAreaSection from "../DetectionArea.jsx";
import SensitivitySliders from "../SensitivitySliders.jsx";
import CalibrationCompleteModal from "./CalibrationCompleteModal.jsx";
import saveExercisesIcon from "../../../public/saveExercisesIcon.png";
import backIcon from "../../../public/back-icon.png";
import { formatKeyDisplay } from "../../../utils/pynputKey.js";
import { groupLandmarksByDetectionArea } from "../../../utils/jointSelection.js";
import usePatientName from "../../../shared/usePatientName.js";

/**
 * EditExercisePage: edit form for an existing exercise's name, key binding,
 * detection area, sensitivity thresholds, and pose options.
 *
 * All state and business logic lives in `useEditExerciseForm`. Detection
 * area and the sensitivity sliders are their own components (they're the
 * most repetitive/complex JSX); the name field, pose preview, pose options,
 * key binding button, and action buttons stay inline here since they're
 * each just a few lines and only used on this page.
 */
const EditExercisePage = () => {
  const [searchParams] = useSearchParams();
  const exerciseNameFromUrl = searchParams.get("exercise");
  const patientName = usePatientName();

  const form = useEditExerciseForm(exerciseNameFromUrl);
  const detectionGroups = groupLandmarksByDetectionArea(form.landmarks);

  return (
    <div className={styles.page}>
      <Header variant="blue">
        {/* Show patient's name and the exercise name in header */}
        {patientName && form.exerciseName && (
          <h1 data-testid="editNewExerciseContextTitle" className={styles.contextTitle}>
            {patientName} <span aria-hidden="true">|</span> {form.exerciseName}
          </h1>
        )}
      </Header>

      <main className={styles.main}>
        {/* Loading / error / info banner, dismissible once loading finishes */}
        {(form.loading || form.message) && (
          <div data-testid="editPageErrorMessagePopup" className={styles.messagePopup} role="status">
            <div data-testid="editPageErrorMessagePopupText" className={styles.messageRow}>
              <span className={styles.messageText}>
                {form.loading ? "Loading..." : form.message}
              </span>
              {form.message && !form.loading && (
                <button
                  data-testid="editPageDismissMessageButton"
                  type="button"
                  className={styles.messageClose}
                  onClick={() => form.setMessage("")}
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
                data-testid="editExerciseNameInput"
                className={styles.fieldInput}
                type="text"
                value={form.exerciseName}
                onChange={(event) => form.setExerciseName(event.target.value)}
                disabled={form.formDisabled}
              />
            </section>

            <section className={styles.calibrationSection}>
              <h2 className={styles.boxTitle}>Current Calibration</h2>

              <div className={styles.poseStack}>
                {/* Start pose (optional) */}
                <div className={styles.poseColumn}>
                  <div
                    className={`${styles.poseFrame} ${
                      !form.startPoseImageUrl ? styles.poseFrameEmpty : ""
                    }`}
                    aria-label={
                      !form.startPoseImageUrl
                        ? "Start pose not recorded"
                        : undefined
                    }
                  >
                    {form.startPoseImageUrl ? (
                      <img
                        data-testid="startPoseImage"
                        className={styles.poseImage}
                        src={form.startPoseImageUrl}
                        alt="Start pose"
                      />
                    ) : (
                      <span data-testid="startPoseImagePlaceholder" className={styles.posePlaceholderText}>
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
                      !form.targetPoseImageUrl ? styles.poseFrameEmpty : ""
                    }`}
                  >
                    {form.targetPoseImageUrl ? (
                      <img
                        data-testid="targetPoseImage"
                        className={styles.poseImage}
                        src={form.targetPoseImageUrl}
                        alt="Target pose"
                      />
                    ) : (
                      <span data-testid="targetPoseImagePlaceholder" className={styles.posePlaceholderText}>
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
                  data-testid="editExerciseStartPoseCheckbox"
                  type="checkbox"
                  checked={form.includeStartPose}
                  onChange={(event) =>
                    form.setIncludeStartPose(event.target.checked)
                  }
                  disabled={form.formDisabled}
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
              onClick={() => form.navigate(form.returnPath)}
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
                data-testid="editExerciseKeyBindingButton"
                type="button"
                className={styles.fieldInput}
                onClick={form.startDetectingKey}
                disabled={form.formDisabled}
              >
                {form.detectingKey
                  ? "Press a key..."
                  : formatKeyDisplay(form.keystroke) || "Click to set key"}
              </button>
            </section>

            <DetectionAreaSection
              groups={detectionGroups}
              selectedJoints={form.selectedJoints}
              disabled={form.formDisabled}
              onFullBodyChange={form.setFullBodySelected}
              isJointSelected={form.isJointSelected}
              countSelectedJointsInGroup={form.countSelectedJointsInGroup}
              isWholeGroupSelected={form.isWholeGroupSelected}
              onToggleJoint={form.toggleJoint}
              onToggleGroup={form.toggleWholeGroup}
            />

            <SensitivitySliders
              toleranceDeg={form.toleranceDeg}
              onToleranceChange={form.setToleranceDeg}
              minMatchRatio={form.minMatchRatio}
              onMinMatchRatioChange={form.setMinMatchRatio}
              holdDurationSeconds={form.holdDurationSeconds}
              onHoldDurationChange={form.setHoldDurationSeconds}
              disabled={form.formDisabled}
            />

            <div className={styles.actionButtons}>
              <button
                data-testid="redoCalibrationButton"
                type="button"
                className={styles.launchBtn}
                onClick={form.handleRedoCalibration}
                disabled={form.actionsDisabled}
              >
                ↺ Redo Calibration
              </button>
              <button
                data-testid="saveEditsButton"
                type="button"
                className={styles.saveBtn}
                onClick={form.handleSaveEdits}
                disabled={form.actionsDisabled}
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

      <CalibrationCompleteModal
        open={form.showCalibrationModal}
        onClose={() => form.setShowCalibrationModal(false)}
        includesStartPose={form.includeStartPose}
      />
    </div>
  );
};

export default EditExercisePage;
