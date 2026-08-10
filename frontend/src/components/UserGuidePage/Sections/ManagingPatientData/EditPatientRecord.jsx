import GuideSection from "../../GuideSection";
import Step from "../../Step";
import stepStyles from "../../../../styles/Step.module.css";
import moreActionsMenu from "../../../../public/screenshots/more-actions-menu.png";
import moreActionsMenuClicked from "../../../../public/screenshots/more-actions-menu-clicked.png";
import editPatientForm from "../../../../public/screenshots/edit-patient-form.png";
import saveChangesButton from "../../../../public/screenshots/save-changes-button.png";
import arrowIcn from "../../../../public/right-arrow.png";
import savedCardUpdated from "../../../../public/screenshots/saved-card-updated.png";

/**
 * EditPatientRecord: user guide section covering how to update an existing
 * patient's personal details from the dashboard.
 * @param {Function} onNavigate - called with a section id to jump to the
 *   next section in the guide ("delete patient record").
 */
function EditPatientRecord({ onNavigate }) {
  return (
    <GuideSection
      id="edit-patient-record"
      title="Edit Patient Record"
      description={
        `Update an existing patient's personal details from the dashboard`
      }
      onNext={() => onNavigate("delete-patient-record")}
      nextLabel="Delete Patient Record"
    >
      <Step
        number="01"
        title="Click on ⋮ and then select the 'Edit Patient Details' option from the menu"
      >
        <img
          className={stepStyles.imgThird}
          src={moreActionsMenu}
          alt="Patient card with more actions icon"
        />
        <img
          className={stepStyles.imgArrowLargeGap}
          src={arrowIcn}
          alt=""
        />
        <img
          className={stepStyles.imgThird}
          src={moreActionsMenuClicked}
          alt="Patient card menu open with Edit Patient Details highlighted"
        />
      </Step>

      <Step
        number="02"
        title="Update the fields in the Edit Patient form"
      >
        <img
          className={stepStyles.imgHalf}
          src={editPatientForm}
          alt="Edit Patient Details form"
        />
      </Step>

      <Step
        number="03"
        title="Click 'Save Changes' to save to the patient's profile"
        description={
          `Changes to the patient's details are automatically saved and reflected 
          in the dashboard.`
        }
      >
        <img
          className={stepStyles.imgThird}
          src={saveChangesButton}
          alt="Save Changes button"
        />
        <img className={stepStyles.imgArrow} src={arrowIcn} alt="" />
        <img
          className={stepStyles.imgTwoThird}
          src={savedCardUpdated}
          alt="Updated patient card in patient list"
        />
      </Step>
    </GuideSection>
  );
}

export default EditPatientRecord;
