import { useState } from "react";

/**
 * Manages joint/landmark selection state shared by Add and Edit exercise
 * forms. `null` selection means "full body" (all joints implicitly selected).
 */
export function useJointSelection(landmarks, initial = null) {
  const [selectedJoints, setSelectedJoints] = useState(initial);

  // Function selects full body (all joints, represented as null) or clears selection
  const setFullBodySelected = (checked) => {
    setSelectedJoints(checked ? null : []);
  };

  // Function returns whether a given joint id is currently selected
  const isJointSelected = (jointId) => {
    if (selectedJoints === null) return true;
    return selectedJoints.includes(jointId);
  };

  // Function returns how many joints within a detection group are selected
  const countSelectedJointsInGroup = (group) => {
    if (selectedJoints === null) return group.joints.length;
    return group.joints.filter((joint) => selectedJoints.includes(joint.id)).length;
  };

  // Function returns whether every joint within a detection group is selected
  const isWholeGroupSelected = (group) => {
    if (selectedJoints === null) return true;
    return (
      group.joints.length > 0 &&
      group.joints.every((joint) => selectedJoints.includes(joint.id))
    );
  };

  // Function toggles a single joint's selection on or off
  const toggleJoint = (jointId) => {
    setSelectedJoints((current) => {
      if (current === null) {
        return landmarks.map((l) => l.id).filter((id) => id !== jointId);
      }
      if (current.includes(jointId)) {
        return current.filter((id) => id !== jointId);
      }
      return [...current, jointId];
    });
  };

  // Function selects or deselects every joint within a detection group at once
  const toggleWholeGroup = (group) => {
    const groupJointIds = group.joints.map((joint) => joint.id);
    setSelectedJoints((current) => {
      if (current === null) {
        const allIds = landmarks.map((l) => l.id);
        return allIds.filter((id) => !groupJointIds.includes(id));
      }
      const groupAlreadySelected = groupJointIds.every((id) => current.includes(id));
      if (groupAlreadySelected) {
        return current.filter((id) => !groupJointIds.includes(id));
      }
      return [...new Set([...current, ...groupJointIds])];
    });
  };

  return {
    selectedJoints,
    // need for Edit's fillFormFromExercise / change-detection
    setSelectedJoints,
    setFullBodySelected,
    isJointSelected,
    countSelectedJointsInGroup,
    isWholeGroupSelected,
    toggleJoint,
    toggleWholeGroup,
  };
}