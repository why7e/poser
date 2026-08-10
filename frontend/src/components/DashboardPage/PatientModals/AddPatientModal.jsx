import styles from "../../../styles/AddPatientModal.module.css";
import usePatientForm from "./usePatientForm.js";
import { PATIENT_NAME_MAX_LENGTH } from "../../../utils/patientName.js";

/**
 * AddPatientModal: modal form for onboarding a new patient
 *  - Shared field state, validation, and photo handling come from the usePatientForm hook
 * @param {Function} onClose - called to dismiss the modal without saving
 * @param {Function} onAdd - called with the built patient payload on submit;
 *   should reject/throw if the save fails so the error can be surfaced here
 */
function AddPatientModal({ onClose, onAdd }) {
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
  } = usePatientForm();

  // Function validates fields, builds the payload (resolves the photo to base64)
  // and delegates the actual save to the parent via onAdd.
  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!validate()) return;

    setIsSubmitting(true);
    setSubmitError(null);
    try {
      const newPatient = await buildPayload();
      await onAdd(newPatient);
    } catch (err) {
      console.error("Failed to add patient:", err);
      setSubmitError(
        err?.message || "Something went wrong while adding the patient. Please try again."
      );
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className={styles.overlay}>
      <div
        data-testid="onboardNewPatientModal"
        className={styles.modal}
        onClick={(e) => e.stopPropagation()}
      >
        {/* header */}
        <div className={styles.modalHeader}>
          <h2 className={styles.modalTitle}>Onboard New Patient</h2>
          <button
            className={styles.closeBtn}
            onClick={onClose}
            aria-label="Close"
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
                  {photoFile ? "Change Photo" : "Upload Photo"}
                </label>
                <input
                  data-testid="onboardNewPatientPhotoUpload"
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
                  <span
                    data-testid="onboardNewPatientPhotoError"
                    className={styles.errorText}
                  >
                    {errors.photo}
                  </span>
                )}
              </div>
            </div>
          </div>

          {/* first name and last name fields row */}
          <div className={styles.row}>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="firstName">
                First Name
              </label>
              <input
                className={`${styles.fieldInput} ${errors.firstName ? styles.inputError : ""}`}
                data-testid="onboardNewPatientFirstNameInput"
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
                  data-testid="onboardNewPatientFirstNameError"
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
                className={`${styles.fieldInput} ${errors.lastName ? styles.inputError : ""}`}
                data-testid="onboardNewPatientLastNameInput"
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
                  data-testid="onboardNewPatientLastNameError"
                  className={styles.errorText}
                >
                  {errors.lastName}
                </span>
              )}
            </div>
          </div>

          {/* medical record number and date of birth row */}
          <div className={styles.row}>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="mrn">
                Medical Record Number (MRN)
              </label>
              <input
                className={`${styles.fieldInput} ${errors.mrn ? styles.inputError : ""}`}
                data-testid="onboardNewPatientMRNInput"
                id="mrn"
                type="text"
                value={mrn}
                onChange={(e) => {
                  setMrn(e.target.value);
                  clearError("mrn");
                }}
              />
              {errors.mrn && (
                <span
                  data-testid="onboardNewPatientMRNError"
                  className={styles.errorText}
                >
                  {errors.mrn}
                </span>
              )}
            </div>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="birthDate">
                Date of Birth (D.O.B)
              </label>
              <input
                className={`${styles.fieldInput} ${errors.birthDate ? styles.inputError : ""}`}
                data-testid="onboardNewPatientBirthdayInput"
                id="birthDate"
                type="date"
                value={birthDate}
                onChange={(e) => {
                  setBirthDate(e.target.value);
                  clearError("birthDate");
                }}
              />
              {errors.birthDate && (
                <span
                  data-testid="onboardNewPatientBirthdayError"
                  className={styles.errorText}
                >
                  {errors.birthDate}
                </span>
              )}
            </div>
          </div>

          {/* gender and rehabilitation type row */}
          <div className={styles.row}>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="gender">
                Gender
              </label>
              <select
                className={styles.fieldSelect}
                data-testid="onboardNewPatientGenderSelect"
                id="gender"
                value={gender}
                onChange={(e) => {
                  setGender(e.target.value);
                  clearError("gender");
                }}
              >
                <option value="">Select</option>
                <option value="Female">Female</option>
                <option value="Male">Male</option>
                <option value="Other">Other</option>
              </select>
              {errors.gender && (
                <span
                  data-testid="onboardNewPatientGenderError"
                  className={styles.errorText}
                >
                  {errors.gender}
                </span>
              )}
            </div>
            <div className={styles.field}>
              <label className={styles.fieldLabel} htmlFor="type">
                Rehabilitation Type
              </label>
              <select
                className={styles.fieldSelect}
                data-testid="onboardNewPatientRehabilitationTypeSelect"
                id="type"
                value={type}
                onChange={(e) => {
                  setType(e.target.value);
                  clearError("type");
                }}
              >
                <option value="">Select</option>
                {REHAB_TYPES.map((t) => (
                  <option key={t} value={t}>
                    {t}
                  </option>
                ))}
              </select>
              {errors.type && (
                <span
                  data-testid="onboardNewPatientRehabTypeError"
                  className={styles.errorText}
                >
                  {errors.type}
                </span>
              )}
            </div>
          </div>
          {submitError && (
            <div
              data-testid="onboardNewPatientSubmitError"
              className={styles.submitError}
            >
              {submitError}
            </div>
          )}

          {/* Cancel and confirm add patient buttons row*/}
          <div className={styles.modalFooter}>
            <button
              data-testid="onboardNewPatientModalCancel"
              type="button"
              className={styles.cancelBtn}
              onClick={onClose}
              disabled={isSubmitting}
            >
              Cancel
            </button>
            <button
              data-testid="onboardNewPatientModalSubmit"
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
  );
}

export default AddPatientModal;
