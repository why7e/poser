import GuideSection from "../../GuideSection";
import Step from "../../Step";
import stepStyles from "../../../../styles/Step.module.css";
import webcamDetected from "../../../../public/screenshots/webcam-detected.png";
import captureStartPose from "../../../../public/screenshots/capture-start-pose.png";
import startPoseCompleted from "../../../../public/screenshots/start-pose-completed.png";

/**
 * StartPose: user guide section covering how to record a patient's resting
 * position (the pose they return to between reps) during calibration.
 * @param {Function} onNavigate - called with a section id to jump to the
 *   next section in the guide ("target pose").
 */
function StartPose({ onNavigate }) {
  return (
    <GuideSection
      id="start-pose"
      title="Capturing Start Pose"
      description="Record the patient's resting position before the movement begins"
      onNext={() => onNavigate("target-pose")}
      nextLabel="Capturing Target Pose"
    >
      <Step
        number="01"
        title="Position the patient in front of the webcam"
        description={
          <>
            Make sure the patient is <strong>DETECTED</strong> in the live webcam preview.
          </>
        }
      >
        <img
          className={stepStyles.imgWide}
          src={webcamDetected}
          alt="Live webcam preview showing patient detected"
        />
      </Step>

      <Step
        number="02"
        title="Click on 'Capture Now' or a timer option to capture the start pose"
        description={
          `Three timer options (3, 5, 10 secs) are available if the clinician 
          needs to step back and demonstrate themselves.`
        }
      >
        <img
          className={stepStyles.imgWide}
          src={captureStartPose}
          alt="Record Start Pose panel with timer options"
        />
      </Step>

      <Step
        number="03"
        title="Click 'Continue...' to confirm the start pose or 'Redo...' to recapture it"
        description={
          `Note: This will be the pose the patient returns to between reps, so it 
          is worth getting right before moving on to capturing the target pose.`
        }
      >
        <img
          className={stepStyles.imgWide}
          src={startPoseCompleted}
          alt="Start Pose Recording Completed confirmation"
        />
      </Step>
    </GuideSection>
  );
}

export default StartPose;
