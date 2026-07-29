import GuideSection from '../../GuideSection';
import Step from '../../Step';
import stepStyles from '../../../../styles/Step.module.css';
import editMappingPatientDetails from '../../../../assets/screenshots/edit-mapping-patient-details.png';
import editMappingLaunchSession from '../../../../assets/screenshots/edit-mapping-launch-session.png';
import editExerciseMappingForm from '../../../../assets/screenshots/edit-exercise-mapping-form.png';
import redoCalibrationSaveEdits from '../../../../assets/screenshots/redo-calibration-save-edits.png';

function EditSavedExercise({ onNavigate }) {
  return (
    <GuideSection
      id="edit-saved-exercise"
      title="Edit Saved Exercise Mapping"
      description="Adjust how precisely a patient must match the pose to trigger the key press in the Add/Edit Exercise Page."
      onNext={() => onNavigate('getting-started-rehab')}
      nextLabel="Getting Started For Rehab"
    >
      <Step
        number="01"
        title='Click on "Edit" to update the specific exercise mapping'
        description="This is available in the Patient's Settings page OR in the Launch Session page."
      >
        <img
          className={stepStyles.imgThird}
          src={editMappingPatientDetails}
          alt="Edit Mapping button on the Patient Details page"
        />
        <img
          className={stepStyles.imgHalf}
          src={editMappingLaunchSession}
          alt="Edit Mapping option in launch session"
        />
      </Step>

      <Step
        number="02"
        title="Update the fields as required"
      >
        <img
          className={stepStyles.imgFull}
          src={editExerciseMappingForm}
          alt="Edit Saved Exercise Mapping form with pose, detection area, and sensitivity fields"
        />
      </Step>

      <Step
        number="03"
        title='Click "Redo Calibration" to start over or "Save Edits" to update mapping'
        description='Reset Calibration is available if want to start over and redo this particular exercise. Pressing Save Edits will take you back to your previous page.'
      >
        <img
          className={stepStyles.imgWide}
          src={redoCalibrationSaveEdits}
          alt='Redo Calibration and Save Edits buttons'
        />
      </Step>
    </GuideSection>
  );
}

export default EditSavedExercise;
