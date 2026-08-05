import { useState } from 'react';
import { PATIENT_NAME_MAX_LENGTH } from '../../../utils/patientName.js';

const REHAB_TYPES = [
  'Sports',
  'Cardiac',
  'Pediatric',
  'Geriatric',
  'Orthopedic',
  'Neurological',
];

const NAME_REGEX = /^[A-Za-z\s'-]+$/;
const MRN_REGEX = /^[A-Za-z0-9-]+$/;
const MAX_PHOTO_SIZE_BYTES = 5 * 1024 * 1024; // 5MB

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

const todayAsIsoDate = () => {
  const today = new Date();
  const year = today.getFullYear();
  const month = String(today.getMonth() + 1).padStart(2, '0');
  const day = String(today.getDate()).padStart(2, '0');
  return `${year}-${month}-${day}`;
};


// shared field state, validation and photo handling for Add/Edit patient modals
function usePatientForm(initialPatient = null) {
  const [firstName, setFirstName] = useState(initialPatient?.firstName || '');
  const [lastName, setLastName] = useState(initialPatient?.lastName || '');
  const [gender, setGender] = useState(initialPatient?.gender || '');
  const [birthDate, setBirthDate] = useState(initialPatient?.birthDate || '');
  const [mrn, setMrn] = useState(initialPatient?.mrn || '');
  const [type, setType] = useState(initialPatient?.type || '');
  const [photoFile, setPhotoFile] = useState(null);
  const [photoPreview, setPhotoPreview] = useState(initialPatient?.photoUrl || null);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errors, setErrors] = useState({});
  const [submitError, setSubmitError] = useState(null);

  const validate = () => {
    const newErrors = {};

    const trimmedFirstName = firstName.trim();
    const trimmedLastName = lastName.trim();

    if (!trimmedFirstName) {
      newErrors.firstName = "First name is required";
    } else if (trimmedFirstName.length > PATIENT_NAME_MAX_LENGTH) {
      newErrors.firstName =
        `First name must be ${PATIENT_NAME_MAX_LENGTH} characters or fewer`;
    } else if (!NAME_REGEX.test(trimmedFirstName)) {
      newErrors.firstName = "First name can only contain letters";
    }

    if (!trimmedLastName) {
      newErrors.lastName = "Last name is required";
    } else if (trimmedLastName.length > PATIENT_NAME_MAX_LENGTH) {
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

  const clearError = (field) => {
    if (errors[field]) {
      setErrors((prev) => {
        const updated = { ...prev };
        delete updated[field];
        return updated;
      });
    }
  };

  // convert the file to base64 so it can travel in the JSON body
  const fileToBase64 = (file) =>
    new Promise((resolve, reject) => {
      const reader = new FileReader();
      reader.onload = () => resolve(reader.result);
      reader.onerror = reject;
      reader.readAsDataURL(file);
    });

  // handling profile picture file selection and preview 
  const handlePhotoChange = (e) => {
    const file = e.target.files[0];
    if (!file) return;

    if (!file.type.startsWith('image/')) {
      setErrors((prev) => ({ ...prev, photo: 'Please select an image file' }));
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

    clearError('photo');
    setPhotoFile(file);

    if (photoPreview) URL.revokeObjectURL(photoPreview);
    setPhotoPreview(URL.createObjectURL(file));
  };

  const handleRemovePhoto = () => {
    if (photoPreview) URL.revokeObjectURL(photoPreview);
    setPhotoFile(null);
    setPhotoPreview(null);
  };

  // builds the payload to send to the backend, resolving the photo to base64 (or keeping
  // the existing photoUrl if nothing new was picked)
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
