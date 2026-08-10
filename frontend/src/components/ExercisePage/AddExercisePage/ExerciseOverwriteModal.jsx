import modalStyles from "../../../styles/Modal.module.css";

/**
 * ExerciseOverwriteModal: confirmation modal shown when the exercise name
 * entered on the Add Exercise page already exists for that patient, and asks
 * whether to overwrite the existing exercise or to pick a different name
 * @param {{
 *   open: boolean,
 *   exerciseName: string,
 *   onCancel: () => void,
 *   onConfirm: () => void,
 * }} props
 */
const ExerciseOverwriteModal = ({ open, exerciseName, onCancel, onConfirm }) => {
  if (!open) return null;

  return (
    <div
      className={modalStyles.modalOverlay}
      onMouseDown={(event) => {
        // Only close when the overlay itself (not the modal) is clicked
        if (event.target === event.currentTarget) {
          onCancel();
        }
      }}
    >
      <div
        data-testid="overwriteExerciseModal"
        className={modalStyles.modal}
        role="dialog"
        aria-modal="true"
        aria-labelledby="overwriteModalTitle"
      >
        <h2 id="overwriteModalTitle" className={modalStyles.modalTitle}>
          Exercise Already Exists
        </h2>

        <p className={modalStyles.modalDescription}>
          An exercise named <strong>{exerciseName}</strong> already
          exists. Would you like to overwrite the existing exercise?
        </p>

        <div className={modalStyles.modalActions}>
          <button
            data-testid="cancelOverwriteExerciseButton"
            type="button"
            className={modalStyles.cancelButton}
            onClick={onCancel}
          >
            Cancel
          </button>

          <button
            data-testid="confirmOverwriteExerciseButton"
            type="button"
            className={modalStyles.confirmButton}
            onClick={onConfirm}
          >
            Overwrite Exercise
          </button>
        </div>
      </div>
    </div>
  );
};

export default ExerciseOverwriteModal;
