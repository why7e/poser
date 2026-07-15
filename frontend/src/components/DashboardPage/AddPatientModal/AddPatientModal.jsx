import { useState } from 'react';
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
  
  // validation of input fields 
  const [errors, setErrors] = useState({});

  const validate = () => {
    const newErrors = {};
    if (!firstName.trim()) newErrors.firstName = "First name is required";
    if (!lastName.trim()) newErrors.lastName = "Last name is required";
    if (!gender) newErrors.gender = "Gender is required";
    if (!birthDate) newErrors.birthDate = "Date of birth is required";
    if (!mrn.trim()) newErrors.mrn = "MRN is required";
    if (!type) newErrors.type = "Rehabilitation type is required";
    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  // handling submission of add patient form 
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validate()) return;

    setIsSubmitting(true);
    try {
      const newPatient = {
        name: `${firstName.trim()} ${lastName.trim()}`,
        gender,
        birthDate,
        mrn: mrn.trim(),
        type,
      };
      await onAdd(newPatient);
    } finally {
      setIsSubmitting(false);
    }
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
              <label 
                className={styles.fieldLabel}
                htmlFor="firstName"
              >
                First Name
              </label>
              <input
                className={`${styles.fieldInput} ${errors.firstName ? styles.inputError : ''}`}
                id="firstName"
                type="text"
                value={firstName}
                onChange={(e) => setFirstName(e.target.value)}
              />
              {errors.firstName && (
                <span className={styles.errorText}>{errors.firstName}</span>
              )}
            </div>
            <div className={styles.field}>
              <label
                className={styles.fieldLabel}
                htmlFor="lastName"
              >
                Last Name
              </label>
              <input
                className={`${styles.fieldInput} ${errors.lastName ? styles.inputError : ''}`}
                id="lastName"
                type="text"
                value={lastName}
                onChange={(e) => setLastName(e.target.value)}
              />
              {errors.lastName && (
                <span className={styles.errorText}>{errors.lastName}</span>
              )}
            </div>
          </div>

          {/* medical record number and date of birth row */}
          <div className={styles.row}>
            <div className={styles.field}>
              <label 
                className={styles.fieldLabel}
                htmlFor="mrn"
              >
                  Medical Record Number (MRN)
              </label>
              <input
                className={`${styles.fieldInput} ${errors.mrn ? styles.inputError : ''}`}
                id="mrn"
                type="text"
                value={mrn}
                onChange={(e) => setMrn(e.target.value)}
              />
              {errors.mrn && (
                <span className={styles.errorText}>{errors.mrn}</span>
              )}
            </div>
            <div className={styles.field}>
              <label
                className={styles.fieldLabel}
                htmlFor="birthDate"
              >
                Date of Birth (D.O.B)
              </label>
              <input
                className={`${styles.fieldInput} ${errors.birthDate ? styles.inputError : ''}`}
                id="birthDate"
                type="date"
                value={birthDate}
                onChange={(e) => setBirthDate(e.target.value)}
              />
              {errors.birthDate && (
                <span className={styles.errorText}>{errors.birthDate}</span>
              )}
            </div>
            
          </div>

          {/* gender and rehabilitation type */}
          <div className={styles.row}>
            <div className={styles.field}>
              <label
                className={styles.fieldLabel}
                htmlFor="gender"
              >
                Gender
              </label>
              <select
                className={styles.fieldSelect}
                id="gender"
                value={gender}
                onChange={(e) => setGender(e.target.value)}
              >
                <option value=''>Select</option>
                <option value="Female">Female</option>
                <option value="Male">Male</option>
              </select>
              {errors.gender && (
                <span className={styles.errorText}>{errors.gender}</span>
              )}
            </div>
            <div className={styles.field}>
              <label
                className={styles.fieldLabel}
                htmlFor="type"
              >
                Rehabilitation Type
              </label>
              <select
                className={styles.fieldSelect}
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
              {errors.type && (
                <span className={styles.errorText}>{errors.type}</span>
              )}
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