// Managing Patient Data
import AddPatientRecord from '../components/UserGuidePage/Sections/ManagingPatientData/AddPatientRecord';
import EditPatientRecord from '../components/UserGuidePage/Sections/ManagingPatientData/EditPatientRecord';
import DeletePatientRecord from '../components/UserGuidePage/Sections/ManagingPatientData/DeletePatientRecord';
import ViewPatientRecord from '../components/UserGuidePage/Sections/ManagingPatientData/ViewPatientRecord';

// Calibration Wizard
import AddNewExercise from '../components/UserGuidePage/Sections/CalibrationWizard/AddNewExercise';
import StartPose from '../components/UserGuidePage/Sections/CalibrationWizard/StartPose';
import TargetPose from '../components/UserGuidePage/Sections/CalibrationWizard/TargetPose';
import SensitivityThresholds from '../components/UserGuidePage/Sections/CalibrationWizard/SensitivityThresholds';
import EditSavedExercise from '../components/UserGuidePage/Sections/CalibrationWizard/EditSavedExercise';
import DeleteSavedExercise from '../components/UserGuidePage/Sections/CalibrationWizard/DeleteSavedExercise';

// Launch Session
import GettingReady from '../components/UserGuidePage/Sections/LaunchSession/GettingReady';
import StartAndStop from '../components/UserGuidePage/Sections/LaunchSession/StartAndStop';
import IngameFeatures from '../components/UserGuidePage/Sections/LaunchSession/IngameFeatures';

// Sections of walkthrough user guide
export const guideSection = {
  'add-patient-record': AddPatientRecord,
  'edit-patient-record': EditPatientRecord,
  'delete-patient-record': DeletePatientRecord,
  'view-full-record': ViewPatientRecord,
  'add-new-exercise': AddNewExercise,
  'start-pose': StartPose,
  'target-pose': TargetPose,
  'sensitivity-thresholds': SensitivityThresholds,
  'edit-saved-exercise': EditSavedExercise,
  'delete-saved-exercise': DeleteSavedExercise,
  'getting-ready': GettingReady,
  'start-and-stop': StartAndStop,
  'in-game-features': IngameFeatures
};
