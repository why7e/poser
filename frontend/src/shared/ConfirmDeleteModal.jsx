import { useState } from "react";
import warningIcn from "../public/warning-icon.png";
import styles from "../styles/Modal.module.css";

/**
 * ConfirmDeleteModal: generic confirmation modal for permanently deleting
 * a record (patient, exercise, etc). Owns its own in-flight/error state so
 * callers just need to supply text and a delete handler.
 *  - Used for deleting patient record and patient exercise mapping
 * @param {{
 *   title: string,
 *   itemName: string,
 *   warningText: string,
 *   confirmLabel?: string,
 *   deletingLabel?: string,
 *   onClose: () => void,
 *   onDelete: () => Promise<void>,
 * }} props
 */
function ConfirmDeleteModal({
  title,
  itemName,
  warningText,
  confirmLabel = "Delete",
  deletingLabel = "Deleting…",
  onClose,
  onDelete,
}) {
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(null);

  const handleDelete = async () => {
    setIsDeleting(true);
    setDeleteError(null);
    try {
      await onDelete();
    } catch (err) {
      console.error("Failed to delete:", err);
      setDeleteError(
        err?.message || "Something went wrong. Please try again.",
      );
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div
      className={styles.modalOverlay}
      onMouseDown={(event) => {
        // Only close via overlay click when nothing is in flight
        if (event.target === event.currentTarget && !isDeleting) {
          onClose();
        }
      }}
    >
      <div
        className={styles.modal}
        role="dialog"
        aria-modal="true"
        aria-labelledby="confirmDeleteTitle"
      >
        <h2 id="confirmDeleteTitle" className={styles.modalTitle}>
          {title}
        </h2>
        <p className={styles.modalDescription}>
          Are you sure you want to delete <strong>{itemName}</strong>?
        </p>

        <div className={styles.warningBox}>
          <div className={styles.warningHeading}>
            <img className={styles.warningIcn} src={warningIcn} alt="" />
            <p>Warning</p>
          </div>
          <p className={styles.warningText}>{warningText}</p>
        </div>

        {deleteError && (
          <p className={styles.errorText} role="alert">
            {deleteError}
          </p>
        )}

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
            type="button"
            className={styles.confirmButton}
            disabled={isDeleting}
            onClick={handleDelete}
          >
            {isDeleting ? deletingLabel : confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

export default ConfirmDeleteModal;