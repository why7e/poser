import GuideSection from "../../GuideSection";
import Step from "../../Step";
import stepStyles from "../../../../styles/Step.module.css";
import moreActionsOpenClick from "../../../../public/screenshots/more-actions-open-click.png";
import moreActionsOpenDelete from "../../../../public/screenshots/more-actions-open-delete.png";
import deleteConfirmModal from "../../../../public/screenshots/delete-confirm-modal.png";
import arrowIcn from "../../../../public/right-arrow.png";

/**
 * DeletePatientRecord: user guide section explaining how to permanently
 * remove a patient's profile and all associated saved data.
 * @param {Function} onNavigate - called with a section id to jump to the
 *   next section in the guide ("view patient record").
 */
function DeletePatientRecord({ onNavigate }) {
  return (
    <GuideSection
      id="delete-patient-record"
      title="Delete Patient Record"
      description={
        `Permanently remove a patient and their saved data in the dashboard`
      }
      onNext={() => onNavigate("view-full-record")}
      nextLabel="View Full Record"
    >
      <Step
        number="01"
        title="Click on ⋮ and select the 'Delete Patient' option from the menu"
      >
        <img
          className={stepStyles.imgThird}
          src={moreActionsOpenClick}
          alt="Patient card with more actions icon"
        />
        <img
          className={stepStyles.imgArrowLargeGap}
          src={arrowIcn}
          alt=""
        />
        <img
          className={stepStyles.imgHalf}
          src={moreActionsOpenDelete}
          alt="Patient card menu open with Delete Patient highlighted"
        />
      </Step>

      <Step
        number="02"
        title="Select 'Confirm' to delete the selected patient"
        description={
          `This cannot be undone. The patient's personal details and exercise 
          mappings will be removed from the records and cannot be recovered.`
        }
      >
        <img
          className={stepStyles.imgWide}
          src={deleteConfirmModal}
          alt="Delete Patient confirmation modal"
        />
      </Step>
    </GuideSection>
  );
}

export default DeletePatientRecord;
