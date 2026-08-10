// Metadata for the four detection-area groups shown in the UI. Landmarks
// (joints) loaded from the backend get bucketed into these groups by their
// `group` field. `null` selection is the convention for "full body" (every
// landmark) across both the Add and Edit exercise pages
export const DETECTION_GROUP_META = [
  { id: "left_upper", label: "Upper Left Limb" },
  { id: "right_upper", label: "Upper Right Limb" },
  { id: "left_lower", label: "Lower Left Limb" },
  { id: "right_lower", label: "Lower Right Limb" },
];

/**
 * Compares two joint selections for equality, null represents "full body"
 * @param {number[]|null} a
 * @param {number[]|null} b
 * @param {number[]} allLandmarkIds - full list of ids, used to expand `null`
 * @returns {boolean} true if the two selections contain the same ids
 */
export const jointSelectionsMatch = (a, b, allLandmarkIds) => {
  // Normalise each side into a sorted array so we can compare positionally
  const asSortedList = (joints) => {
    if (joints === null) {
      return [...allLandmarkIds].sort((x, y) => x - y);
    }
    return [...joints].sort((x, y) => x - y);
  };

  const left = asSortedList(a);
  const right = asSortedList(b);
  if (left.length !== right.length) return false;
  return left.every((id, index) => id === right[index]);
};

/**
 * Converts the in-memory joint selection into the shape the API expects:
 * `null` for "full body", otherwise the explicit list of joint ids
 * @param {number[]|null} selectedJoints
 * @param {number[]} allLandmarkIds
 * @returns {number[]|null}
 */
export const jointsForApi = (selectedJoints, allLandmarkIds) => {
  if (selectedJoints === null) return null;

  // Even if the user explicitly selected every joint (rather than toggling
  // "Full Body"), normalise that to null so the backend treats it the same
  if (
    allLandmarkIds.length > 0 &&
    jointSelectionsMatch(selectedJoints, null, allLandmarkIds)
  ) {
    return null;
  }
  return selectedJoints;
};

/**
 * Buckets a flat landmarks list into the four detection-area groups for
 * rendering (each group carries its own `{id, label}` joints array)
 * @param {Array<{id: number, label: string, group: string}>} landmarks
 */
export const groupLandmarksByDetectionArea = (landmarks) =>
  DETECTION_GROUP_META.map((group) => ({
    ...group,
    joints: landmarks
      .filter((landmark) => landmark.group === group.id)
      .map((landmark) => ({ id: landmark.id, label: landmark.label })),
  }));
