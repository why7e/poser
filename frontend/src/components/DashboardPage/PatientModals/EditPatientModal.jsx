// reuse same styling
import styles from "../../../styles/AddPatientModal.module.css";
import usePatientForm from "./usePatientForm.js";
import { PATIENT_NAME_MAX_LENGTH } from "../../../utils/patientName.js";

/**
 * EditPatientModal: modal form for updating an existing patient's personal details
 *  - Reuses usePatientForm for field state/validation, prefilled from `patient`
 * @param {object} patient - the patient being edited; must include patientId
 *   and the editable fields (firstName, lastName, gender, birthDate, mrn,
 *   type, photoUrl) to prefill the form
 * @param {Function} onClose - called to dismiss the modal without saving
 * @param {Function} onEdit - called with (patientId, payload) on submit;
 *   should reject/throw if the save fails so the error can be surfaced here
 */
function EditPatientModal({ patient, onClose, onEdit }) {
  // Prefill edit patient's form so clincian can edit exisiting personal details 
  const {
    REHAB_TYPES,
    fields: { firstName, lastName, gender, birthDate, mrn, type },
    setters: {
      setFirstName,
      setLastName,
      setGender,
      setBirthDate,
      setMrn,
      setType,
    },
    photo: { photoFile, photoPreview },
    errors,
    isSubmitting,
    setIsSubmitting,
    validate,
    clearError,
    submitError,
    setSubmitError,
    handlePhotoChange,
    handleRemovePhoto,
    buildPayload,
  } = usePatientForm(patient);

  // Validates fields, builds the payload and delegates the save to the
  // parent through onEdit using this patient's id.
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validate()) return;

    setIsSubmitting(true);
    setSubmitError(null);
    try {
      const payload = await buildPayload();
      await onEdit(patient.patientId, payload);
    } catch (err) {
      console.error("Failed to edit patient:", err);
      setSubmitError(
        err?.message || "Something went wrong while saving changes. Please try again."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className={styles.overlay}>
      <div
        data-testid="editPatientDetailsModal"
        className={styles.modal}
        onClick={(e) => e.stopPropagation()}
      >
        <div className={styles.modalHeader}>
          <h2 className={styles.modalTitle}>Edit Patient Details</h2>
          <button
            className={styles.closeBtn}
            onClick={onClose}
            aria-label="Close"
          >
            &times;
          </button>
        </div>

        <form className={styles.modalBody} onSubmit={handleSubmit}>
          {/* photo prefilled with photoPreview */}
          <div className={styles.photoField}>
            <span className={styles.fieldLabel}>Patient Photo</span>
            <div className={styles.photoRow}>
              {photoPreview ? (
                <img
                  src={photoPreview}
                  alt="Patient preview"
                  className={styles.photoPreview}
                />
              ) : (
                <div className={styles.photoPlaceholder}>No photo</div>
              )}
              <div className={styles.photoUploadActions}>
                <label
                  data-testid="editPatientPhotoUpload"
                  htmlFor="photo"
                  className={styles.photoUploadBtn}
                >
                  {photoFile || photoPreview ? "Change Photo" : "Upload Photo"}
                </label>
                <input
                  id="photo"
                  type="file"
                  accept="image/*"
                  className={styles.photoInput}
                  onChange={handlePhotoChange}
                />
                {(photoFile || photoPreview) && (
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

          {/* first name and last name row */}
          <div className={styles.row}>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="firstName">
                First Name
              </label>
              <input
                data-testid="editPatientFirstNameInput"
                className={`${styles.fieldInput} ${errors.firstName ? styles.inputError : ""}`}
                id="firstName"
                type="text"
                maxLength={PATIENT_NAME_MAX_LENGTH}
                value={firstName}
                onChange={(e) => {
                  setFirstName(e.target.value);
                  clearError("firstName");
                }}
              />
              {errors.firstName && (
                <span
                  data-testid="editPatientFirstNameError"
                  className={styles.errorText}
                >
                  {errors.firstName}
                </span>
              )}
            </div>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="lastName">
                Last Name
              </label>
              <input
                data-testid="editPatientLastNameInput"
                className={`${styles.fieldInput} ${errors.lastName ? styles.inputError : ""}`}
                id="lastName"
                type="text"
                maxLength={PATIENT_NAME_MAX_LENGTH}
                value={lastName}
                onChange={(e) => {
                  setLastName(e.target.value);
                  clearError("lastName");
                }}
              />
              {errors.lastName && (
                <span
                  data-testid="editPatientLastNameError"
                  className={styles.errorText}
                >
                  {errors.lastName}
                </span>
              )}
            </div>
          </div>

          {/* medical record number (mrn) and date of birth (DOB) row */}
          <div className={styles.row}>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="mrn">
                Medical Record Number (MRN)
              </label>
              <input
                data-testid="editPatientMRNInput"
                className={`${styles.fieldInput} ${errors.mrn ? styles.inputError : ""}`}
                id="mrn" type="text" value={mrn}
                onChange={(e) => { setMrn(e.target.value); clearError("mrn"); }}
              />
              {errors.mrn && (
                <span className={styles.errorText}>{errors.mrn}</span>
              )}
            </div>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="birthDate">
                Date of Birth (D.O.B)
              </label>
              <input
                data-testid="editPatientBirthdayInput"
                className={`${styles.fieldInput} ${errors.birthDate ? styles.inputError : ""}`}
                id="birthDate" type="date" value={birthDate}
                onChange={(e) => { setBirthDate(e.target.value); clearError("birthDate"); }}
              />
              {errors.birthDate && (
                <span
                  data-testid="editPatientBirthdayError"
                  className={styles.errorText}
                >
                  {errors.birthDate}
                </span>
              )}
            </div>
          </div>

          {/* gender and type row */}
          <div className={styles.row}>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="gender">
                Gender
              </label>
              <select
                data-testid="editPatientGenderSelect"
                className={styles.fieldSelect} id="gender" value={gender}
                onChange={(e) => { setGender(e.target.value); clearError("gender"); }}
              >
                <option value="">Select</option>
                <option value="Female">Female</option>
                <option value="Male">Male</option>
                <option value="Other">Other</option>
              </select>
              {errors.gender && (
                <span className={styles.errorText}>{errors.gender}</span>
              )}
            </div>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="type">
                Rehabilitation Type
              </label>
              <select
                data-testid="editPatientRehabilitationTypeSelect"
                className={styles.fieldSelect} id="type" value={type}
                onChange={(e) => { setType(e.target.value); clearError("type"); }}
              >
                <option value="">Select</option>
                {REHAB_TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
              </select>
              {errors.type && (
                <span className={styles.errorText}>{errors.type}</span>
              )}
            </div>
          </div>

          {submitError && (
            <div className={styles.submitError}>{submitError}</div>
          )}
          
          {/* Cancel and submit buttons row */}
          <div className={styles.modalFooter}>
            <button
              data-testid="cancelEditPatientDetailsButton"
              type="button"
              className={styles.cancelBtn}
              onClick={onClose}
              disabled={isSubmitting}
            >
              Cancel
            </button>
            <button
              data-testid="confirmEditPatientDetailsButton"
              type="submit"
              className={styles.addBtn}
              disabled={isSubmitting}
            >
              {isSubmitting ? "Saving..." : "Save Changes"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

export default EditPatientModal;
