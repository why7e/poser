import GuideSection from "../../GuideSection";
import Step from "../../Step";
import stepStyles from "../../../../styles/Step.module.css";
import clickDeleteMapping from "../../../../public/screenshots/click-delete-mapping.png";
import deleteExerciseModal from "../../../../public/screenshots/delete-exercise-modal.png";

/**
 * DeleteSavedExercise: user guide section explaining how to permanently
 * remove a patient's calibrated exercise mapping.
 * @param {Function} onNavigate - called with a section id to jump to the
 *   next section in the guide ("getting ready for launch session").
 */
function DeleteSavedExercise({ onNavigate }) {
  return (
    <GuideSection
      id="delete-saved-exercise"
      title="Delete Saved Exercise"
      description={
        `Remove a patient's calibrated exercise mapping from the Patient's
        Settings Page.`
      }
      onNext={() => onNavigate("getting-ready")}
      nextLabel="Getting Ready For Launch Session"
    >
      <Step
        number="01"
        title="Click on 'Delete' to remove the specific exercise mapping"
      >
        <img
          className={stepStyles.imgHalf}
          src={clickDeleteMapping}
          alt="Delete button on an exercise mapping card"
        />
      </Step>

      <Step
        number="02"
        title="Select 'Delete Exercise' to delete the selected mapping"
        description={
          `This cannot be undone. The patient's calibrated exercise mapping will 
          be removed from the records and cannot be recovered.`
        }
      >
        <img
          className={stepStyles.imgWide}
          src={deleteExerciseModal}
          alt="Confirmation modal for deleting an exercise mapping"
        />
      </Step>
    </GuideSection>
  );
}

export default DeleteSavedExercise;
