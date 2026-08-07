import GuideSection from "../../GuideSection";
import Step from "../../Step";
import stepStyles from "../../../../styles/Step.module.css";
import startSessionButton from "../../../../public/screenshots/start-session-button.png";
import sessionActiveState from "../../../../public/screenshots/session-active-state.png";
import endSessionButton from "../../../../public/screenshots/end-session-button.png";

/**
 * StartAndStop: user guide section covering how to begin and end a live
 * rehabilitation session, and how to confirm the session started correctly.
 * @param {Function} onNavigate - called with a section id to jump to the
 *   next section in the guide ("in game features").
 */
function StartAndStop({ onNavigate }) {
  return (
    <GuideSection
      id="start-and-stop"
      title="Starting and Stopping Session"
      description="Begin the live session and end it when the patient is finished."
      onNext={() => onNavigate("in-game-features")}
      nextLabel="Useful In-game Features"
    >
      <Step
        number="01"
        title={"Click 'Start Session' to start the patient's rehabilitation"}
      >
        <img
          className={stepStyles.imgTwoThird}
          src={startSessionButton}
          alt="Start Session button"
        />
      </Step>

      <Step
        number="02"
        title="Confirm Session is Active"
        description={
          `Check it now reads 'End Session' and any exercises you didn't select 
          are greyed out (i.e. deactivated).`
        }
      >
        <img
          className={stepStyles.imgFull}
          src={sessionActiveState}
          alt="Session active icon is on"
        />
      </Step>

      <Step
        number="03"
        title="Now you can begin the rehabilitation session"
        description={
          `See In-game features tab to enhance your experience during an active session.`
        }
      />

      <Step
        number="04"
        title="Click 'Stop Session' to end"
      >
        <img
          className={stepStyles.imgTwoThird}
          src={endSessionButton}
          alt="End Session button"
        />
      </Step>
    </GuideSection>
  );
}

export default StartAndStop;
