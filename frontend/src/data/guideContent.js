// The sidebar and content area that the user guide will read from
export const guideNav = [
  {
    section: 'Managing Patient Data',
    items: [
      { id: 'add-patient-record', label: 'Add Patient Record' },
      { id: 'edit-patient-record', label: 'Edit Patient Record' },
      { id: 'delete-patient-record', label: 'Delete Patient Record' },
      { id: 'view-full-record', label: 'View Full Record' },
    ],
  },
  {
    section: 'Calibration Wizard',
    items: [
      { id: 'add-new-exercise', label: 'Add New Exercise' },
      { id: 'start-pose', label: 'Start Pose', indent: true },
      { id: 'target-pose', label: 'Target Pose', indent: true },
      { id: 'sensitivity-thresholds', label: 'Sensitivity Thresholds', indent: true },
      { id: 'edit-saved-exercise', label: 'Edit Saved Exercise' },
      { id: 'delete-patient-exercise', label: 'Delete Patient Exercise' },
    ],
  },
  {
    section: 'Launch Session',
    items: [
      { id: 'mapping-selection', label: 'Mapping Selection' },
      { id: 'start-and-stop', label: 'Start and Stop' },
      { id: 'other-features', label: 'Other features' },
    ],
  },
];