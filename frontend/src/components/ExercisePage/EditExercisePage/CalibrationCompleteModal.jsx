import modalStyles from "../../../styles/Modal.module.css";

/**
 * CalibrationCompleteModal: success modal shown right after finishing calibration
 * @param {{ open: boolean, onClose: () => void, includesStartPose: boolean }} props
 */
const CalibrationCompleteModal = ({ open, onClose, includesStartPose }) => {
  if (!open) return null;

  return (
    <div
      data-testid="recalibrationCompleteModal"
      className={modalStyles.modalOverlay}
      onMouseDown={(event) => {
        // Only close when the overlay itself (not the modal) is clicked
        if (event.target === event.currentTarget) {
          onClose();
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
          data-testid="recalibrationCompleteModalCloseButton"
          type="button"
          className={modalStyles.modalClose}
          onClick={onClose}
          aria-label="Close"
        >
          ×
        </button>
        <h2 id="calibrationCompleteTitle" className={modalStyles.modalTitle}>
          Calibration Complete
        </h2>
        <p className={modalStyles.modalDescription}>
          {includesStartPose
            ? "Your start and target poses have been recorded successfully."
            : "Your target pose has been recorded successfully."}{" "}
          You can keep editing this exercise, then click{" "}
          <strong>Save Edits</strong> when you are done.
        </p>
      </div>
    </div>
  );
};

export default CalibrationCompleteModal;
