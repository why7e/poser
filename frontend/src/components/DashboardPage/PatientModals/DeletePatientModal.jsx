import { useState } from "react";
import warningIcn from "../../../public/warning-icon.png";
import styles from "../../../styles/Modal.module.css";

/**
 * DeletePatientModal: confirmation modal for permanently deleting a
 * patient's profile and all associated data
 * @param {object} patient - the patient to delete; must include patientId,
 *   firstName, and lastName for display and the delete request
 * @param {Function} onClose - called to dismiss the modal without deleting
 * @param {Function} onDelete - called with patientId to perform the delete;
 *   should reject/throw if the delete fails so the error can be surfaced here
 */
function DeletePatientModal({ patient, onClose, onDelete }) {
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(null);

  // Function that handles submission of delete patient form
  const handleDelete = async () => {
    setIsDeleting(true);
    setDeleteError(null);
    try {
      await onDelete(patient.patientId);
    } catch (err) {
      console.error("Failed to delete patient:", err);
      setDeleteError(
        err?.message ||
          "Something went wrong while deleting this patient. Please try again.",
      );
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className={styles.modalOverlay}>
      <div className={styles.modal} onClick={(e) => e.stopPropagation()}>
        <h2 className={styles.modalTitle}>Delete Patient</h2>
        <p className={styles.modalDescription}>
          Are you sure you want to delete{" "}
          <strong>
            {" "}
            {patient.firstName} {patient.lastName}
          </strong>
          {" ?"}
        </p>
        {/* Warning description to alert user of consequences of deleting a patient's record */}
        <div className={styles.warningBox}>
          <div className={styles.warningHeading}>
            <img className={styles.warningIcn} src={warningIcn} alt="" />
            <p>Warning</p>
          </div>
          <p className={styles.warningText}>
            By deleting this patient’s profile you won’t be able to recover
            their details or exercise mappings.
          </p>
        </div>
        {deleteError && <p className={styles.errorText}>{deleteError}</p>}

        {/* Cancel and Confirm deletion buttons row */}
        <div className={styles.modalActions}>
          <button
            type="button"
            className={styles.cancelButton}
            onClick={onClose}
            disabled={isDeleting}
          >
            Cancel
          </button>
          <button
            className={styles.confirmButton}
            disabled={isDeleting}
            onClick={handleDelete}
          >
            {isDeleting ? "...Deleting" : "Delete Patient"}
          </button>
        </div>
      </div>
    </div>
  );
}

export default DeletePatientModal;
