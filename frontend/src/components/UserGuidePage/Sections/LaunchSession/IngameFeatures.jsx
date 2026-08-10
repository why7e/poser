import GuideSection from "../../GuideSection";
import Step from "../../Step";
import stepStyles from "../../../../styles/Step.module.css";
import fullScreenBefore from "../../../../public/screenshots/fullscreen-before.png";
import fullScreenAfter from "../../../../public/screenshots/fullscreen-after.png";
import arrowIcn from "../../../../public/right-arrow.png";
import endSessionModal from "../../../../public/screenshots/end-session-modal.png";
import exerciseReportExcel from "../../../../public/screenshots/exercise-report-excel.png";
import pinIcon from "../../../../public/screenshots/pin-icon.png";
import pinnedOverGame from "../../../../public/screenshots/pinned-over-game.png";

/**
 * IngameFeatures: user guide section covering extra controls available
 * during an active session: full screen toggle, ending the session and
 * downloading the report, and pinning the app window on top of a game.
 * This is the final guide section, so no onNavigate param and no "Next" button 
 * is shown.
 */
function IngameFeatures() {
  return (
    <GuideSection
      id="in-game-features"
      title="Useful In-game Features"
      description={
        `A few extra controls that make it easier to run and monitor a live session.`
      }
    >
      <Step
        number="01"
        title="Click on the Full Screen icon to maximise the app's screen"
        description={
          `The session's live webcam view can be maximised and minimised by clicking 
          on the screen sizing icon.`
        }
      >
        <img
          className={stepStyles.imgThird}
          src={fullScreenBefore}
          alt="Session in progress with camera preview at default size"
        />
        <img className={stepStyles.imgArrowLargeGap} src={arrowIcn} alt="" />
        <img
          className={stepStyles.imgHalf}
          src={fullScreenAfter}
          alt="Camera preview maximised to full screen"
        />
      </Step>

      <Step
        number="02"
        title="Click on 'End Session' to see the Exercise Logging Report"
        description={
          `An Excel spreadsheet can be downloaded that gives a session summary 
          and the repetition details of the active exercises.`
        }
      >
        <img
          className={stepStyles.imgThird}
          src={endSessionModal}
          alt="Session complete modal showing total repetitions and exercise summary"
        />
        <img className={stepStyles.imgArrow} src={arrowIcn} alt="" />
        <img
          className={stepStyles.imgTwoThird}
          src={exerciseReportExcel}
          alt="Downloaded Excel report with session summary and repetition details"
        />
      </Step>

      <Step
        number="03"
        title="Click on Pin to make the app's window stay on top"
        description={
          `This keeps the camera preview visible above other windows, so the 
          clinician can monitor the patient's movements and verify the system is 
          reading them correctly while a game is running.`
        }
      >
        <img className={stepStyles.imgFifth} src={pinIcon} alt="Pin icon" />
        <img className={stepStyles.imgArrowLargeGap} src={arrowIcn} alt="" />
        <img
          className={stepStyles.imgTwoThird}
          src={pinnedOverGame}
          alt="Pinned camera preview overlaying a game window"
        />
      </Step>
    </GuideSection>
  );
}

export default IngameFeatures;
