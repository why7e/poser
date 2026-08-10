import GuideSection from "../../GuideSection";
import Step from "../../Step";
import stepStyles from "../../../../styles/Step.module.css";
import startTargetPose from "../../../../public/screenshots/start-target-pose.png";
import captureTargetPose from "../../../../public/screenshots/capture-target-pose.png";
import targetPoseCompleted from "../../../../public/screenshots/target-pose-completed.png";

/**
 * TargetPose: user guide section covering how to record the pose a patient
 * reaches at the top of the movement, completing exercise calibration.
 * @param {Function} onNavigate - called with a section id to jump to the
 *   next section in the guide ("sensitivity thresholds").
 */
function TargetPose({ onNavigate }) {
  return (
    <GuideSection
      id="target-pose"
      title="Capturing Target Pose"
      description="Record the pose the patient reaches at the top of the movement"
      onNext={() => onNavigate("sensitivity-thresholds")}
      nextLabel="Tweaking Sensitivity Thresholds"
    >
      <Step
        number="01"
        title="Click on 'Target Pose' to begin the snapshot"
        description="Skip this step if you didn't select start pose."
      >
        <img
          className={stepStyles.imgWide}
          src={startTargetPose}
          alt="Start Pose Recording Completed confirmation"
        />
      </Step>

      <Step
        number="02"
        title="Click on 'Capture Now' or a timer option to capture the target pose"
        description={
          `Same as Start Pose, make sure patient is in the frame of the live 
          webcam preview and timer options (3, 5, 10 secs) are also available.`
        }
      >
        <img
          className={stepStyles.imgWide}
          src={captureTargetPose}
          alt="Record Target Pose panel with timer options"
        />
      </Step>

      <Step
        number="03"
        title="Click 'Save Exercise' to save mapping or 'Redo Target Pose' to recapture"
        description={
          `Saving the exercise will confirm the calibration and take you back to 
          the Patient's settings page where you can manage the exercise mappings.`
        }
      >
        <img
          className={stepStyles.imgWide}
          src={targetPoseCompleted}
          alt="Target Pose Recording Completed confirmation"
        />
      </Step>
    </GuideSection>
  );
}

export default TargetPose;
