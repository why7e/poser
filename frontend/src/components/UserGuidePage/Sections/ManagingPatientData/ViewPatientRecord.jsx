import GuideSection from "../../GuideSection";
import Step from "../../Step";
import stepStyles from "../../../../styles/Step.module.css";
import patientListViewIcon from "../../../../public/screenshots/patient-list-view-icon.png";
import patientCardClick from "../../../../public/screenshots/patient-card-click.png";
import patientDetailView from "../../../../public/screenshots/patient-detail-view.png";
import arrowIcn from "../../../../public/right-arrow.png";

/**
 * ViewPatientRecord: user guide section covering how to view a patient's
 * personal details and previously saved exercise mappings.
 * @param {Function} onNavigate - called with a section id to jump to the
 *   next section in the guide ("add new exercise").
 */
function ViewPatientRecord({ onNavigate }) {
  return (
    <GuideSection
      id="view-full-record"
      title="View Full Patient Record"
      description={
        `Cross reference or audit patient's personal details and/or their 
        previously saved exercise mappings`
      }
      onNext={() => onNavigate("add-new-exercise")}
      nextLabel="Add New Exercise"
    >
      <Step
        number="01"
        title="Click on the List View icon to view the patient's personal details"
      >
        <img
          className={stepStyles.imgFull}
          src={patientListViewIcon}
          alt="Patient List with list view icon highlighted"
        />
      </Step>

      <Step
        number="02"
        title="Click on the patient's card to view patient's details and exercise mappings"
        description="Learn how to make new exercise mapping in the Add New Exercise tab."
      >
        <img
          className={stepStyles.imgThird}
          src={patientCardClick}
          alt="Patient card"
        />
        <img
          className={stepStyles.imgArrow}
          src={arrowIcn}
          alt=""
        />
        <img
          className={stepStyles.imgTwoThird}
          src={patientDetailView}
          alt="Patient details and exercise mapping view"
        />
      </Step>
    </GuideSection>
  );
}

export default ViewPatientRecord;
