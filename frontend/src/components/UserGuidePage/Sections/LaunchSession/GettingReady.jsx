import GuideSection from "../../GuideSection";
import Step from "../../Step";
import stepStyles from "../../../../styles/Step.module.css";
import launchSessionPatientDetails from "../../../../public/screenshots/launch-session-patient-details.png";
import launchSessionDashboardMenu from "../../../../public/screenshots/launch-session-dashboard-menu.png";
import activeExercisesList from "../../../../public/screenshots/active-exercises-list.png";
import toggleExerciseMappings from "../../../../public/screenshots/toggle-exercise-mappings.png";
import cameraPreviewDetected from "../../../../public/screenshots/camera-preview-detected.png";

/**
 * GettingReadyForSession: user guide section covering pre-session setup:
 * selecting active exercise mappings and verifying the webcam is tracking
 * the patient before starting.
 * @param {Function} onNavigate - called with a section id to jump to the
 *   next guide section ("start and stop").
 */
function GettingReadyForSession({ onNavigate }) {
  return (
    <GuideSection
      id="mapping-selection"
      title="Getting Ready For Session"
      description={
        `Choose which exercise mappings are active for this session and check 
        live webcam.`
      }
      onNext={() => onNavigate("start-and-stop")}
      nextLabel="Starting and stopping a session"
    >
      <Step
        number="01"
        title="Click on 'Launch Session' to go to a Patient's Session page"
        description={
          `This is available in Patient's Settings page OR by clicking into the 
          More Actions Menu in the Dashboard Page.`
        }
      >
        <img
          className={stepStyles.imgHalf}
          src={launchSessionPatientDetails}
          alt="Launch Session button on the Patient Details page"
        />
        <img
          className={stepStyles.imgHalf}
          src={launchSessionDashboardMenu}
          alt="Launch Session option in the dashboard More Actions menu"
        />
      </Step>

      <Step
        number="02"
        title="Review the list of previously mapped movements"
        description={
          `You can click on Edit Exercise Mapping if you want to make any changes 
          for the patient before starting therapy.`
        }
      >
        <img
          className={stepStyles.imgHalf}
          src={activeExercisesList}
          alt="Active Exercises list showing mapped movements"
        />
      </Step>

      <Step
        number="03"
        title="Toggle on the specific mappings you want to use for this rehabilitation session"
        description={
          `Note: You cannot add new exercises or unselect them when a 'Session 
          Is In Progress'.`
        }
      >
        <img
          className={stepStyles.imgHalf}
          src={toggleExerciseMappings}
          alt="Toggling on exercise mappings for the session"
        />
      </Step>

      <Step
        number="04"
        title="Check the live camera preview is working and the patient is DETECTED"
        description="A skeleton overlay should be tracking the patient correctly."
      >
        <img
          className={stepStyles.imgWide}
          src={cameraPreviewDetected}
          alt="Camera Preview panel showing patient detected with skeleton overlay"
        />
      </Step>
    </GuideSection>
  );
}

export default GettingReadyForSession;
