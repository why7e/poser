import { useState, useRef } from 'react';
import styles from './AddPatientModal.module.css';

const REHAB_TYPES = [
  'Cardiac',
  'Geriatric',
  'Neurological',
  'Orthopedic',
  'Pediatric',
  'Sports',
]

function AddPatientModal({ onClose, onAdd }) {
  const [firstName, setFirstName] = useState('');
  const [lastName, setLastName] = useState('');
  const [gender, setGender] = useState('');
  const [birthDate, setBirthDate] = useState('');
  const [mrn, setMrn] = useState('');
  const [type, setType] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  
  // handling submission of add patient form 
  const handleSubmit = async (e) => {
    e.preventDefault();

    setIsSubmitting(true);

    const newPatient = {
      name: `${firstName.trim()} ${lastName.trim()}`,
      gender,
      birthDate,
      mrn: mrn.trim(),
      type,
    };

    await onAdd(newPatient);
    setIsSubmitting(false);
  };

  return (
    <div className={styles.overlay}>
      <div className= {styles.modal} onClick={(e) => e.stopPropagation()}>
        {/* header */}
        <div className={styles.modalHeader}>
          <h2 className={styles.modalTitle}>Onboard New Patient</h2>
          <button
            className={styles.closeBtn}
            onClick={onClose} aria-label="Close"
          >
            &times;
          </button>
        </div>

        <form className={styles.modalBody} onSubmit={handleSubmit}>
          {/* TO DO: display error messages for invalid input field */}
          {/* name fields row */}
          <div className={styles.row}>
            <div className={styles.field}>
              <label htmlFor="firstName">First Name</label>
              <input
                id="firstName"
                type="text"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
              />
            </div>
            <div className={styles.field}>
              <label htmlFor="lastName">Last Name</label>
              <input
                id="lastName"
                type="text"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
              />
            </div>
          </div>

          {/* medical record number and date of birth row */}
          <div className={styles.row}>
            <div className={styles.field}>
              <label htmlFor="mrn">Medical Record Number (MRN) </label>
              <input
                id="mrn"
                type="text"
                value={mrn}
                onChange={(e) => setMrn(e.target.value)}
              />
            </div>
            <div className={styles.field}>
              <label htmlFor="birthDate">Date of Birth (D.O.B)</label>
              <input
                id="birthDate"
                type="date"
                value={birthDate}
                onChange={(e) => setBirthDate(e.target.value)}
              />
            </div>
            
          </div>

          {/* gender and rehabilitation type */}
          <div className={styles.row}>
            <div className={styles.field}>
              <label htmlFor="gender">Gender</label>
              <select
                id="gender"
                value={gender}
                onChange={(e) => setGender(e.target.value)}
              >
                <option value=''>Select</option>
                <option value="Female">Female</option>
                <option value="Male">Male</option>
              </select>
            </div>
            <div className={styles.field}>
              <label htmlFor="type">Rehabilitation Type</label>
              <select
                id="type"
                value={type}
                onChange={(e) => setType(e.target.value)}
              >
                <option value=''>Select</option>
                {REHAB_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
            </div>
          </div>

          <div className={styles.modalFooter}>
            <button
              type="button"
              className={styles.cancelBtn}
              onClick={onClose}
              disabled={isSubmitting}
            >
              Cancel
            </button>
            <button
              type="submit"
              className={styles.addBtn}
              disabled={isSubmitting}
            >
              Add Patient
            </button>
          </div>
        </form>
      </div>
    </div>
  )
}

export default AddPatientModal