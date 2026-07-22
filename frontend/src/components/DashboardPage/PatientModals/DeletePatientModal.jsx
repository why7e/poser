import { useState } from 'react'
import warningIcn from '../../../assets/warning-icon.png';
import styles from '../../../styles/DeletePatientModal.module.css';

function DeletePatientModal({ patient, onClose, onDelete }) {
  const [isDeleting, setIsDeleting] = useState(false);
  const [deleteError, setDeleteError] = useState(null);

  // handling submission of delete patient form 
  const handleDelete = async () => {
    setIsDeleting(true);
    setDeleteError(null);
    try {
      await onDelete(patient.patientId);
    } catch (err) {
      console.error('Failed to delete patient:', err);
      setDeleteError(
        err?.message || 'Something went wrong while deleting this patient. Please try again.'
      );
    } finally {
      setIsDeleting(false);
    }
  };

  return (
    <div className={styles.overlay}>
      <div className={styles.modal} onClick={(e) => e.stopPropagation()}>
        <div className={styles.modalHeader}>
          <h2 className={styles.modalTitle}>
            Delete Patient
          </h2>
          <button
            className={styles.closeBtn}
            onClick={onClose} aria-label="Close"
          >
            &times;
          </button>
        </div>
        <div className={styles.modalBody}>
          <p className={styles.confirmText}>
            Are you sure you want to delete {' '}
            <strong> {patient.firstName} {patient.lastName}</strong>{' ?'}
          </p>
          <div className={styles.warningBox}>
            <div className={styles.warningHeading}>
              <img
                className={styles.warningIcn}
                src={warningIcn}
                alt=""
              />
              <p>Warning</p>
            </div>
            <p className={styles.warningText}>
              By deleting this patient’s profile you won’t be able to recover their details or exercise mappings.
            </p>
          </div>
          {deleteError && (
            <p className={styles.errorText}>{deleteError}</p>
          )}
        </div>
        <div className={styles.modalFooter}>
          <button
            type="button"
            className={styles.cancelBtn}
            onClick={onClose}
            disabled={isDeleting}
          >
            Cancel
          </button>
          <button
            className={styles.confirmBtn}
            disabled={isDeleting}
            onClick={handleDelete}
          >
            {isDeleting ? '...Deleting' : 'Confirm'}
          </button>
        </div>
      </div>
    </div>
  )
}

export default DeletePatientModal