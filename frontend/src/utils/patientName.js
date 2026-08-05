export const PATIENT_NAME_MAX_LENGTH = 50;
export const PATIENT_NAME_DISPLAY_LENGTH = 14;
const LAST_NAME_ABBREVIATION_LENGTH = 4;

function normaliseNamePart(value) {
  return String(value || "").trim();
}

function shouldAbbreviate(firstName, lastName) {
  return `${normaliseNamePart(firstName)} ${normaliseNamePart(lastName)}`.trim()
    .length > PATIENT_NAME_DISPLAY_LENGTH;
}

export function formatPatientFirstName(firstName, lastName) {
  const first = normaliseNamePart(firstName);
  if (!first || !shouldAbbreviate(first, lastName)) return first;

  return `${first.charAt(0).toUpperCase()}.`;
}

export function formatPatientLastName(firstName, lastName) {
  const last = normaliseNamePart(lastName);
  if (!last || !shouldAbbreviate(firstName, last)) return last;
  if (last.length <= LAST_NAME_ABBREVIATION_LENGTH) return last;

  return `${last.slice(0, LAST_NAME_ABBREVIATION_LENGTH)}...`;
}

export function formatPatientName(firstName, lastName) {
  return [
    formatPatientFirstName(firstName, lastName),
    formatPatientLastName(firstName, lastName),
  ]
    .filter(Boolean)
    .join(" ");
}
