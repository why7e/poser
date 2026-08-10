import GuideSection from "../../GuideSection";
import Step from "../../Step";
import stepStyles from "../../../../styles/Step.module.css";
import onboardCardGridView from "../../../../public/screenshots/onboard-card-grid-view.png";
import onboardCardListView from "../../../../public/screenshots/onboard-card-list-view.png";
import addPatientForm from "../../../../public/screenshots/add-patient-form.png";
import clickAddPatient from "../../../../public/screenshots/click-add-patient.png";
import arrowIcn from "../../../../public/right-arrow.png";
import savedCard from "../../../../public/screenshots/saved-card.png";

/**
 * AddPatientRecord: user guide section covering how to onboard a new
 * patient from the dashboard, including required fields and where the
 * saved profile appears afterwards.
 * @param {Function} onNavigate - called with a section id to jump to the
 *   next section in the guide ("edit patient record").
 */
function AddPatientRecord({ onNavigate }) {
  return (
    <GuideSection
      id="add-patient-record"
      title="Add Patient Record"
      description="Create a new patient profile from the dashboard"
      onNext={() => onNavigate("edit-patient-record")}
      nextLabel="Edit Patient Record"
    >
      <Step
        number="01"
        title="Click on 'Onboard New Patient' on the Dashboard"
        description={
          `This can be found in both grid and table views. You can change views 
          using the icons underneath the search bar.`
        }
      >
        <img
          className={stepStyles.imgFifth}
          src={onboardCardGridView}
          alt="Onboard New Patient card in grid view"
        />
        <img
          className={stepStyles.imgWide}
          src={onboardCardListView}
          alt="Onboard New Patient card in table view"
        />
      </Step>

      <Step
        number="02"
        title="Fill in the Onboard Patient form"
        description="Patient photo is optional. All other fields are required."
      >
        <img
          className={stepStyles.imgHalf}
          src={addPatientForm}
          alt="Onboard New Patient form"
        />
      </Step>

      <Step
        number="03"
        title="Click 'Add Patient' to save new profile"
        description={
          `The patient's profile will appear as a card on the dashboard. You can 
          also use the search bar in the top right corner to help you find 
          patients via their name or MRN.`
        }
      >
        <img
          className={stepStyles.imgThird}
          src={clickAddPatient}
          alt="Click add patient button"
        />
        <img className={stepStyles.imgArrow} src={arrowIcn} alt="" />
        <img
          className={stepStyles.imgTwoThird}
          src={savedCard}
          alt="New patient card added to the patient list"
        />
      </Step>
    </GuideSection>
  );
}

export default AddPatientRecord;
