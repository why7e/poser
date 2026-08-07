import GuideSection from "../../GuideSection";
import Step from "../../Step";
import stepStyles from "../../../../styles/Step.module.css";
import jointAngleSlider from "../../../../public/screenshots/joint-angle-slider.png";
import matchRatioSlider from "../../../../public/screenshots/match-ratio-slider.png";
import holdDurationSlider from "../../../../public/screenshots/hold-duration-slider.png";
import saveEditsThresholds from "../../../../public/screenshots/save-edits-thresholds.png";

/**
 * SensitivityThresholds: user guide section explaining the three sliders
 * (joint angle tolerance, match ratio, hold duration) that control how
 * strictly a patient's movement must match a calibrated pose.
 * @param {Function} onNavigate - called with a section id to jump to the
 *   next section in the guide ("edit saved exercise").
 */
function SensitivityThresholds({ onNavigate }) {
  return (
    <GuideSection
      id="sensitivity-thresholds"
      title="Tweaking Sensitivity Thresholds"
      description={
        `Adjust how precisely a patient must match the pose to trigger the key 
        press in the Add/Edit Exercise Page.`
      }
      onNext={() => onNavigate("edit-saved-exercise")}
      nextLabel="Edit Saved Exercise"
    >
      <Step
        number="01"
        title="Drag the Joint Angle Tolerance Slider"
        description={
          `To widen or narrow how closely the patient must match the target angle. 
          The default is 20 degrees leeway.`
        }
      >
        <img
          className={stepStyles.imgTwoThird}
          src={jointAngleSlider}
          alt="Joint Angle Tolerance Ranges slider"
        />
      </Step>

      <Step
        number="02"
        title="Drag the Match Ratio Slider"
        description={
          `Controls how closely a patient's movement must match the calibrated 
          pose before it counts as a successful repetition. A higher match ratio 
          requires a more precise, exact match to the demonstrated movement, while 
          a lower match ratio allows more variation (useful for patients with 
          limited range of motion or difficulty holding a precise position). 
          Note: If too few joints were selected, the match ratio should be adjusted 
          accordingly (e.g. 85% match ratio won't be reasonable for two bones).`
        }
      >
        <img
          className={stepStyles.imgTwoThird}
          src={matchRatioSlider}
          alt="Match Ratio slider"
        />
      </Step>

      <Step
        number="03"
        title="Drag the Hold Duration Slider"
        description={
          `To set how long the pose must be held before the key registers. 
          The default is 0 seconds.`
        }
      >
        <img
          className={stepStyles.imgTwoThird}
          src={holdDurationSlider}
          alt="Hold Duration slider"
        />
      </Step>

      <Step
        number="04"
        title="Review thresholds and click on 'Save Edits' to apply changes."
        description={
          `Clinician should keep in mind the specific patient's ability when 
          adjusting thresholds. Tightening tolerances too far can make the exercise 
          difficult for patients with limited range of motion.`
        }
        warning
      >
        <img
          className={stepStyles.imgWide}
          src={saveEditsThresholds}
          alt="Sensitivity Thresholds panel with Redo Calibration and Save Edits buttons"
        />
      </Step>
    </GuideSection>
  );
}

export default SensitivityThresholds;
