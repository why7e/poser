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
  const [photoFile, setPhotoFile] = useState(null);
  const [photoPreview, setPhotoPreview] = useState(null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  
  // validation of input fields 
  const [errors, setErrors] = useState({});

  // basic validation to check if input is not empty 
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

  const clearError = (field) => {
    if (errors[field]) {
      setErrors((prev) => {
        const updated = { ...prev };
        delete updated[field];
        return updated;
      });
    }
  };

  // handling submission of add patient form 
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validate()) return;

    setIsSubmitting(true);
    try {
      const profilePic = photoFile ? await fileToBase64(photoFile) : null;

      const newPatient = {
        name: `${firstName.trim()} ${lastName.trim()}`,
        gender,
        birthDate,
        mrn: mrn.trim(),
        type,
        photo: profilePic,
      };

      await onAdd(newPatient);
    } finally {
      setIsSubmitting(false);
    }
  };

  // handling profile picture file selection and preview 
  const handlePhotoChange = (e) => {
    const file = e.target.files[0];
    if (!file) return;

    if (!file.type.startsWith('image/')) {
      setErrors((prev) => ({ ...prev, photo: 'Please select an image file' }));
      return;
    }

    clearError('photo');
    setPhotoFile(file);

    // revoke old preview url before creating and setting a new one
    if (photoPreview) URL.revokeObjectURL(photoPreview);
    setPhotoPreview(URL.createObjectURL(file));
  };

  const handleRemovePhoto = () => {
    if (photoPreview) URL.revokeObjectURL(photoPreview);
    setPhotoFile(null);
    setPhotoPreview(null);
  };

  // convert the file to base64 so it can travel in the JSON body
  const fileToBase64 = (file) =>
    new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });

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
          {/* patient photo upload */}
          <div className={styles.photoField}>
            <label className={styles.fieldLabel} htmlFor="photo">
              Patient Photo
            </label>
            <div className={styles.photoRow}>
              {photoPreview ? (
                <img
                  src={photoPreview}
                  alt="Patient profile preview"
                  className={styles.photoPreview}
                />
              ) : (
                <div className={styles.photoPlaceholder}>No photo</div>
              )}

              <div className={styles.photoUploadActions}>
                <label htmlFor="photo" className={styles.photoUploadBtn}>
                  {photoFile ? 'Change Photo' : 'Upload Photo'}
                </label>
                <input
                  id="photo"
                  type="file"
                  accept="image/*"
                  className={styles.photoInput}
                  onChange={handlePhotoChange}
                />
                {photoFile && (
                  <button
                    type="button"
                    className={styles.photoRemoveBtn}
                    onClick={handleRemovePhoto}
                  >
                    Remove
                  </button>
                )}
                {errors.photo && (
                  <span className={styles.errorText}>{errors.photo}</span>
                )}
              </div>
            </div>
          </div>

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
                onChange={(e) => {
                  setFirstName(e.target.value);
                  clearError('firstName');
                }}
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
                onChange={(e) => {
                  setLastName(e.target.value);
                  clearError('lastName');
                }}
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
                onChange={(e) => {
                  setMrn(e.target.value);
                  clearError('mrn');
                }}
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
                onChange={(e) => {
                  setBirthDate(e.target.value);
                  clearError('birthDate');
                }}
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
                onChange={(e) => {
                  setGender(e.target.value);
                  clearError('gender');
                }}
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
                onChange={(e) => {
                  setType(e.target.value);
                  clearError('type');
                }}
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