// constants
export const PATIENT_NAME_MAX_LENGTH = 50;
export const PATIENT_NAME_DISPLAY_LENGTH = 14;
const LAST_NAME_ABBREVIATION_LENGTH = 4;

/**
 * Helper function that normalises an individual name component
 *  - converts null/undefined values into an empty string and
 *  - removes leading/trailing whitespace so formatting functions can safely
 *    operate on the result
 *
 * @param {string | null | undefined} value - Name component
 * @returns {string} Trimmed name component
 */
const normaliseNamePart = (value) => {
  return String(value || "").trim();
}

/**
 * Helper function that determines whether the patient's displayed name should be
 * abbreviated
 *  - decision is based on the combined length of the first and last name after 
 *    whitespace has been normalised
 *
 * @param {string} firstName - patient's first name
 * @param {string} lastName - patient's last name
 * @returns {boolean} True if the name exceeds the display limit
 */
const shouldAbbreviate = (firstName, lastName) => {
  return `${normaliseNamePart(firstName)} ${normaliseNamePart(lastName)}`.trim()
    .length > PATIENT_NAME_DISPLAY_LENGTH;
}


/**
 * Function formats the patient's first name for compact display
 *  - if the combined name exceeds the display limit, the first name is shortened
 *    to its capitalised initial.
 * 
 * @param {string} firstName - patient's first name
 * @param {string} lastName - patient's last name
 * @returns {string} Formatted first name
 */
export function formatPatientFirstName(firstName, lastName) {
  const first = normaliseNamePart(firstName);
  if (!first || !shouldAbbreviate(first, lastName)) return first;

  return `${first.charAt(0).toUpperCase()}.`;
}

/**
 * Function formats the patient's last name for compact display
 *  - Long last names are truncated while shorter names remain unchanged
 *
 * @param {string} firstName - patient's first name
 * @param {string} lastName - patient's last name
 * @returns {string} Formatted last name
 */
export function formatPatientLastName(firstName, lastName) {
  const last = normaliseNamePart(lastName);
  if (!last || !shouldAbbreviate(firstName, last)) return last;
  if (last.length <= LAST_NAME_ABBREVIATION_LENGTH) return last;

  return `${last.slice(0, LAST_NAME_ABBREVIATION_LENGTH)}...`;
}

/**
 * Formats a patient's name for compact display
 *  - abbreviating the first name to an initial if the full name would otherwise 
 *    be too long for grid card layout
 * @param {string} firstName - patient's first name
 * @param {string} lastName - patient's last name
 * @returns {string} the full name
 */
export function formatPatientName(firstName, lastName) {
  return [
    formatPatientFirstName(firstName, lastName),
    formatPatientLastName(firstName, lastName),
  ]
    .filter(Boolean)
    .join(" ");
}
