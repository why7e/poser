import GuideSection from "../../GuideSection";
import Step from "../../Step";
import stepStyles from "../../../../styles/Step.module.css";
import patientCardDashboard from "../../../../public/screenshots/dashboard-card-click.png";
import patientRowDashboard from "../../../../public/screenshots/dashboard-row-click.png";
import addNewExerciseClick from "../../../../public/screenshots/add-new-exercise-click.png";
import exerciseNameField from "../../../../public/screenshots/exercise-name-field.png";
import keyBindingField from "../../../../public/screenshots/key-binding-field.png";
import detectionAreaSelect from "../../../../public/screenshots/detection-area-select.png";
import sensitivityThresholdsPreview from "../../../../public/screenshots/sensitivity-thresholds.png";
import poseOptions from "../../../../public/screenshots/pose-options.png";
import startCalibrationButton from "../../../../public/screenshots/start-calibration-btn.png";

/**
 * AddNewExercise: user guide section that walks clinicians through creating a
 * new exercise mapping for a patient, from opening the patient card through
 * to starting calibration.
 * @param {Function} onNavigate - called with a section id to jump to the
 *   next section in the guide ("start pose").
 */
function AddNewExercise({ onNavigate }) {
  return (
    <GuideSection
      id="add-new-exercise"
      title="Add New Exercise"
      description={
        `Create a new movement-to-key mapping for a patient from the dashboard page`
      }
      onNext={() => onNavigate("start-pose")}
      nextLabel="Capturing Start Pose"
    >
      <Step
        number="01"
        title="Click on the patient card in the Dashboard"
        description={
          `To navigate to the Patient's settings page where you manage the 
          patient's exercise mappings`
        }
      >
        <img
          className={stepStyles.imgThird}
          src={patientCardDashboard}
          alt="Patient card on the dashboard"
        />
        <img
          className={stepStyles.imgWide}
          src={patientRowDashboard}
          alt="Patient table row on the dashboard"
        />
      </Step>

      <Step
        number="02"
        title="Click on 'Add New Exercise'"
        description="To start calibrating an exercise mapping for this patient"
      >
        <img
          className={stepStyles.imgWide}
          src={addNewExerciseClick}
          alt="Patient details view with Add New Exercise button highlighted"
        />
      </Step>

      <Step
        number="03"
        title="Name the Exercise"
        description="e.g. Shoulder Abduction"
      >
        <img
          className={stepStyles.imgTwoThird}
          src={exerciseNameField}
          alt="Exercise Name input field"
        />
      </Step>

      <Step
        number="04"
        title="Set the Key Binding by pressing a keyboard key"
        description={
          `This is the key this movement will trigger during the rehabilitation session.`
        }
      >
        <img
          className={stepStyles.imgTwoThird}
          src={keyBindingField}
          alt="Key Binding field"
        />
      </Step>

      <Step
        number="05"
        title="Select the Detection Area"
        description={`
          This is the joints/limbs the system should track during a session. 
          It is set to full body by default.`
        }
      >
        <img
          className={stepStyles.imgTwoThird}
          src={detectionAreaSelect}
          alt="Detection Area selection panel"
        />
      </Step>

      <Step
        number="06"
        title="Adjust Sensitivity Thresholds"
        description="See the Sensitivity Thresholds tab for more details."
      >
        <img
          className={stepStyles.imgTwoThird}
          src={sensitivityThresholdsPreview}
          alt="Sensitivity Thresholds panel preview"
        />
      </Step>

      <Step
        number="07"
        title="Pick Pose Options"
        description="Target Pose is required."
      >
        <img
          className={stepStyles.imgTwoThird}
          src={poseOptions}
          alt="Pose Options panel with Start Pose and Target Pose checkboxes"
        />
      </Step>

      <Step
        number="08"
        title="Click 'Start Calibration' to move to pose capture"
      >
        <img
          className={stepStyles.imgTwoThird}
          src={startCalibrationButton}
          alt="Start Calibration button"
        />
      </Step>
    </GuideSection>
  );
}

export default AddNewExercise;
