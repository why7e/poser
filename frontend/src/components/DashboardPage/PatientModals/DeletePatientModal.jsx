import { useState } from 'react'
import warningIcn from '../../../assets/warning-icon.png';
import styles from '../../../styles/DeletePatientModal.module.css';

function DeletePatientModal({ patient, onClose, onDelete }) {
  const [isDeleting, setIsDeleting] = useState(false);
  
  // handling submission of delete patient form 
  const handleDelete = async () => {
    setIsDeleting(true);
    
    // delete patient from patients 
    try {
      await onDelete(patient.patientId);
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
            type="submit"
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