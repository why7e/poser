import { useState } from "react";
import { PATIENT_NAME_MAX_LENGTH } from "../../../utils/patientName.js";

// constants
const REHAB_TYPES = [
  "Sports",
  "Cardiac",
  "Pediatric",
  "Geriatric",
  "Orthopedic",
  "Neurological",
];
const NAME_REGEX = /^[A-Za-z\s'-]+$/;
const MRN_REGEX = /^[A-Za-z0-9-]+$/;
const MAX_PHOTO_SIZE_BYTES = 5 * 1024 * 1024; // 5MB

/**
 * isValidDate: checks whether a string is a real calendar date in "YYYY-MM-DD" format
 * @param {string} value - date string to validate.
 * @returns {boolean} true if value is a valid ISO date.
 */
const isValidDate = (value) => {
  const match = /^(\d{4})-(\d{2})-(\d{2})$/.exec(value);
  if (!match) return false;

  const [, year, month, day] = match.map(Number);
  const parsed = new Date(Date.UTC(year, month - 1, day));
  return (
    parsed.getUTCFullYear() === year &&
    parsed.getUTCMonth() === month - 1 &&
    parsed.getUTCDate() === day
  );
};

/**
 * todayAsIsoDate: returns today's date as an ISO "YYYY-MM-DD" string, for 
 * comparing against a submitted date of birth.
 * @returns {string} today's date in ISO format.
 */
const todayAsIsoDate = () => {
  const today = new Date();
  const year = today.getFullYear();
  const month = String(today.getMonth() + 1).padStart(2, "0");
  const day = String(today.getDate()).padStart(2, "0");
  return `${year}-${month}-${day}`;
};

/**
 * usePatientForm: shared field state, validation, and photo handling for
 * the Add/Edit patient modals
 * @param {object|null} initialPatient - existing patient to prefill the form
 *   from (edit mode), or null to start blank (add mode). Should have:
 *   { firstName, lastName, gender, birthDate, mrn, type, photoUrl }
 * @returns {object} field values/setters, validation state and helpers, and
 *   photo upload handlers, for use by the Add/Edit patient modal components
 */
function usePatientForm(initialPatient = null) {
  const [firstName, setFirstName] = useState(initialPatient?.firstName || "");
  const [lastName, setLastName] = useState(initialPatient?.lastName || "");
  const [gender, setGender] = useState(initialPatient?.gender || "");
  const [birthDate, setBirthDate] = useState(initialPatient?.birthDate || "");
  const [mrn, setMrn] = useState(initialPatient?.mrn || "");
  const [type, setType] = useState(initialPatient?.type || "");
  const [photoFile, setPhotoFile] = useState(null);
  const [photoPreview, setPhotoPreview] = useState(initialPatient?.photoUrl || null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState(null);

  /**
   * Function validates all form fields and updates `errors` accordingly.
   *  - ensures all fields are filled out (with patient photo as an exception)
   * @returns {boolean} true if the form is valid (no errors)
   */
  const validate = () => {
    const newErrors = {};

    const trimmedFirstName = firstName.trim();
    const trimmedLastName = lastName.trim();

    if (!trimmedFirstName) {
      newErrors.firstName = "First name is required";
      // checks first name is no more than 50 characters in length
    } else if (trimmedFirstName.length > PATIENT_NAME_MAX_LENGTH) {
      newErrors.firstName =
        `First name must be ${PATIENT_NAME_MAX_LENGTH} characters or fewer`;
    } else if (!NAME_REGEX.test(trimmedFirstName)) {
      newErrors.firstName = "First name can only contain letters";
    }

    if (!trimmedLastName) {
      newErrors.lastName = "Last name is required";
    } else if (trimmedLastName.length > PATIENT_NAME_MAX_LENGTH) {
      // checks last name is no more than 50 characters in length
      newErrors.lastName =
        `Last name must be ${PATIENT_NAME_MAX_LENGTH} characters or fewer`;
    } else if (!NAME_REGEX.test(trimmedLastName)) {
      newErrors.lastName = "Last name can only contain letters";
    }

    if (!gender) newErrors.gender = "Gender is required";
    if (!birthDate) {
      newErrors.birthDate = "Date of birth is required";
    } else if (!isValidDate(birthDate)) {
      newErrors.birthDate = "Date of birth is invalid";
    } else if (birthDate > todayAsIsoDate()) {
      newErrors.birthDate = "Date of birth cannot be in the future";
    }

    if (!mrn.trim()) {
      newErrors.mrn = "MRN is required";
    } else if (!MRN_REGEX.test(mrn.trim())) {
      // check that mrn contains only letters, numbers, or dashes
      newErrors.mrn = "MRN can only contain letters, numbers, and dashes";
    }

    if (!type) newErrors.type = "Rehabilitation type is required";

    setErrors(newErrors);
    return Object.keys(newErrors).length === 0;
  };

  /**
   * Function that clears the validation error for a single field, when the user
   * starts correcting it.
   * @param {string} field - key of the field to clear (e.g. "firstName").
   */
  const clearError = (field) => {
    if (errors[field]) {
      setErrors((prev) => {
        const updated = { ...prev };
        delete updated[field];
        return updated;
      });
    }
  };

  // fileToBase64: convert the file to base64 so it can travel in the JSON body
  const fileToBase64 = (file) =>
    new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });

  // Function that handles profile picture file selection and preview 
  const handlePhotoChange = (e) => {
    const file = e.target.files[0];
    if (!file) return;

    if (!file.type.startsWith("image/")) {
      setErrors((prev) => ({ ...prev, photo: "Please select an image file" }));
      return;
    }

    // checks that the photo file is not greater than 5MB
    if (file.size > MAX_PHOTO_SIZE_BYTES) {
      setErrors((prev) => ({
        ...prev,
        photo: `Image must be smaller than ${MAX_PHOTO_SIZE_BYTES / (1024 * 1024)}MB`,
      }));
      return;
    }

    clearError("photo");
    setPhotoFile(file);

    if (photoPreview) URL.revokeObjectURL(photoPreview);
    setPhotoPreview(URL.createObjectURL(file));
  };

  // handleRemovePhoto: clears the currently selected/previewed photo, releasing 
  // its object URL
  const handleRemovePhoto = () => {
    if (photoPreview) URL.revokeObjectURL(photoPreview);
    setPhotoFile(null);
    setPhotoPreview(null);
  };

  // Function that builds the payload to send to the backend, resolving the photo 
  // to base64 (or keeps existing photoUrl if nothing new was picked)
  const buildPayload = async () => {
    const photoData = photoFile ? await fileToBase64(photoFile) : photoPreview;
    return {
      first_name: firstName.trim(),
      last_name: lastName.trim(),
      gender,
      date_of_birth: birthDate,
      mrn: mrn.trim(),
      rehabilitation_type: type,
      photo: photoData,
    };
  };

  return {
    REHAB_TYPES,
    fields: { firstName, lastName, gender, birthDate, mrn, type },
    setters: { setFirstName, setLastName, setGender, setBirthDate, setMrn, setType },
    photo: { photoFile, photoPreview },
    errors,
    submitError,
    setSubmitError,
    isSubmitting,
    setIsSubmitting,
    validate,
    clearError,
    handlePhotoChange,
    handleRemovePhoto,
    buildPayload,
  };
}

export default usePatientForm;
