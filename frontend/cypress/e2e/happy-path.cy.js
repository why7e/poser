import {
  clearPatientDatabase,
  createPatient,
  deletePatient,
  editPatientDetails,
  addNewExercise,
  verifyExerciseCard,
  createExercise,
  setSliderValue,
  fillInOnboardingForm,
} from "../support/helpers";


// describe("Create patient (list/grid view)", () => {
//   beforeEach(() => {
//     clearPatientDatabase()
//     // Go to Dashboard from Welcome Page
//     cy.visit("http://localhost:5173/");
//     cy.location("pathname").should("eq", "/");
//     cy.get("body").should("contain.text", "Go to Dashboard");
//     cy.get('[data-testid="goToDashboardButtonFromWelcomePage"]').click();
//     cy.location("pathname").should("eq", "/dashboard");
//   })
//   it("patient is created successfully from grid view", () => {
//     createPatient();
//     //Add patient modal should not be opened at this stage
//     cy.get('[data-testid="onboardNewPatientModal"]').should("not.exist");

//     // Check if the newly created patient exists on the dashboard in grid view
//     // Patient card should exist with patient name and type of rehab visible
//     cy.get('[data-testid="patientCard-12345"]')
//       .within(() => {
//         cy.get('[data-testid="patientNameGrid-12345"]').should("be.visible").and("contain.text", "Vanessa Huang");
//         cy.get('[data-testid="patientTypeGrid-12345"]').should("be.visible").and("contain.text", "Sports");
//       })
//   });
//   it("patient is created successfully from list view", () => {
//     // Switch to list view
//     cy.get('[data-testid="patientViewSwitchToListButton"]').click();
//     cy.get('[data-testid="onboardNewPatientButtonListView"]').click();
//     fillInOnboardingForm();

//     //Add patient modal should not be opened at this stage
//     cy.get('[data-testid="onboardNewPatientModal"]').should("not.exist");

//     // Patient list should exist with patient name and type of rehab visible
//     cy.get('[data-testid="patientList-12345"]')
//       .within(() => {
//         cy.get('[data-testid="patientFirstNameList-12345"]').should("be.visible").and("contain.text", "Vanessa");
//         cy.get('[data-testid="patientLastNameList-12345"]').should("be.visible").and("contain.text", "Huang");
//         cy.get('[data-testid="patientBirthdateList-12345"]').should("be.visible").and("contain.text", "2004-10-20");
//         cy.get('[data-testid="patientMRNList-12345"]').should("be.visible").and("contain.text", "12345");
//         cy.get('[data-testid="patientTypeList-12345"]').should("be.visible").and("contain.text", "Sports");
//         cy.get('[data-testid="patientGenderList-12345"]').should("be.visible").and("contain.text", "F");
//       });
//   });
//   it("pressing cancel when creating a patient profile won't actually create a patient", () => {
//     cy.get('[data-testid="onboardNewPatientButtonGridView"]').click();

//     cy.get('[data-testid="onboardNewPatientModal"]').should("be.visible");

//     // Clicking cancel should close the modal
//     cy.get('[data-testid="onboardNewPatientModalCancel"]').click();
//     cy.get('[data-testid="onboardNewPatientModal"]').should("not.exist");

//     // Should have no patients
//     cy.get('[data-testid^="patientCard-"]').should("have.length", 0);
//   });
// });

// describe("Delete patient (list/grid view)", () => {
//   beforeEach(() => {
//     clearPatientDatabase()
//     // 1. Go to Dashboard from Welcome Page
//     cy.visit("http://localhost:5173/");
//     cy.location("pathname").should("eq", "/");
//     cy.get("body").should("contain.text", "Go to Dashboard");
//     cy.get('[data-testid="goToDashboardButtonFromWelcomePage"]').click();
//     cy.location("pathname").should("eq", "/dashboard");

//     createPatient();
//   })
//   it("deletes a patient successfully from grid view", () => {
//     cy.get('[data-testid="patientCard-12345"]')
//       .within(() => {
//         // Click on more actions -> Delete patient
//         cy.get('[data-testid="patientMoreActionsButton"]').click();
//         cy.get('[data-testid="deletePatientMenuButton"]')
//           .should("be.visible")
//           .click();
//       });
//     deletePatient();
//     cy.get('[data-testid="patientCard-12345"]').should("not.exist");
//   });

//   it("deletes a patient successfully from list view", () => {
//     cy.get('[data-testid="patientViewSwitchToListButton"]').click();

//     cy.get('[data-testid="patientList-12345"]')
//       .within(() => {
//         // Click on more actions -> Delete patient
//         cy.get('[data-testid="patientMoreActionsButton"]').click();
//         cy.get('[data-testid="deletePatientMenuButton"]')
//           .should("be.visible")
//           .click();
//       });
//     deletePatient();
//     cy.get('[data-testid="patientList-12345"]').should("not.exist");
//   });

//   it("Pressing cancel when deleting a patient won't actually delete the patient", () => {

//     cy.get('[data-testid="patientCard-12345"]')
//       .within(() => {
//         cy.get('[data-testid="patientMoreActionsButton"]').click();
//         cy.get('[data-testid="deletePatientMenuButton"]').click();
//       });
//     cy.get('[data-testid="deleteModal"]').should("be.visible");
//     cy.get('[data-testid="deleteModalCancelButton"]').click();
//     cy.get('[data-testid="deleteModal"]').should("not.exist");
//     // Patient should still exist
//     cy.get('[data-testid^="patientCard-"]').should("have.length", 1);
//   })
// });

// describe("Edit patient details (list/grid view)", () => {
//   beforeEach(() => {
//     clearPatientDatabase()
//     cy.visit("http://localhost:5173/");
//     cy.get('[data-testid="goToDashboardButtonFromWelcomePage"]').click();

//     createPatient();
//   })
//   it("edits patient details from a grid view", () => {
//     cy.get('[data-testid="patientCard-12345"]')
//       .within(() => {
//         cy.get('[data-testid="patientMoreActionsButton"]').click();
//         cy.get('[data-testid="editPatientDetailsMenuButton"]')
//           .should("be.visible")
//           .click();
//       });
//     editPatientDetails();
//     cy.get('[data-testid="patientCard-123456"]')
//       .should("exist")
//       .and("be.visible")
//       .within(() => {
//         cy.get('[data-testid="patientNameGrid-123456"]').should("be.visible").and("contain.text", "V. Huan...");
//         cy.get('[data-testid="patientTypeGrid-123456"]').should("be.visible").and("contain.text", "Pediatric");
//       });
//   });

//   it("edits patient details from a list view", () => {
//     cy.get('[data-testid="patientViewSwitchToListButton"]').click();
//     cy.get('[data-testid="patientList-12345"]')
//       .within(() => {
//         // Click on more actions -> Edit patient
//         cy.get('[data-testid="patientMoreActionsButton"]').click();
//         cy.get('[data-testid="editPatientDetailsMenuButton"]')
//           .should("be.visible")
//           .click();
//       });
//     editPatientDetails();
//     cy.get('[data-testid="patientList-123456"]')
//       .should("exist")
//       .and("be.visible")
//       .within(() => {
//         cy.get('[data-testid="patientFirstNameList-123456"]').should("be.visible").and("contain.text", "V.");
//         cy.get('[data-testid="patientLastNameList-123456"]').should("be.visible").and("contain.text", "Huan...");
//         cy.get('[data-testid="patientBirthdateList-123456"]').should("be.visible").and("contain.text", "2004-10-21");
//         cy.get('[data-testid="patientMRNList-123456"]').should("be.visible").and("contain.text", "123456");
//         cy.get('[data-testid="patientTypeList-123456"]').should("be.visible").and("contain.text", "Pediatric");
//         cy.get('[data-testid="patientGenderList-123456"]').should("be.visible").and("contain.text", "Other");
//       });
//   });
// });

describe("Patient Details Page -> Add new exercise", () => {

  beforeEach(() => {
    clearPatientDatabase()
    cy.visit("http://localhost:5173/");
    cy.get('[data-testid="goToDashboardButtonFromWelcomePage"]').click();

    createPatient();

    cy.get('[data-testid="patientCard-12345"]').click()
    cy.location("pathname").should("include", "/patient/");
  })

  // describe("Patient details page", () => {
  //   it("Check all patient details are displayed correctly", () => {
  //     // Context title in the patient details page should display the patient name
  //     cy.get('[data-testid="patientDetailContextTitle"]').should("contain.text", "Vanessa Huang");

  //     cy.get('[data-testid="patientProfilePhoto"]')
  //       .should("be.visible")
  //       .and("have.attr", "alt", "Vanessa Huang's profile")
  //       .and("have.attr", "src")
  //       .and("not.be.empty");

  //     cy.get('[data-testid="patientDetailsFirstName"]')
  //       .should("have.text", "Vanessa");

  //     cy.get('[data-testid="patientDetailsLastName"]')
  //       .should("have.text", "Huang");

  //     cy.get('[data-testid="patientDetailsGender"]')
  //       .should("have.text", "Female");

  //     cy.get('[data-testid="patientDetailsBirthdate"]')
  //       .should("contain.text", "20/10/2004");

  //     cy.get('[data-testid="patientDetailsRehabType"]')
  //       .should("have.text", "Sports");

  //     cy.get('[data-testid="patientDetailsMRN"]')
  //       .should("have.text", "12345");
  //   })
  // })

  describe("Add new exercise", () => {
    beforeEach(() => {
      cy.get('[data-testid="addNewExerciseButton"]').click();

      cy.location("pathname")
        .should("match", /^\/patient\/[^/]+\/exercises\/new$/);

      cy.get('[data-testid="addNewExerciseNameInput"]')
        .should("be.visible");

      cy.get('[data-testid="startCalibrationButton"]')
        .should("be.visible");

      // Context title in add exercise page should contain patient name - Vanessa Huang
      cy.get('[data-testid="addNewExerciseContextTitle"]')
        .should("exist")
        .and("have.text", "Vanessa Huang");

    });

    it("binds a keyboard key", () => {
      // Successful key binding
      cy.get('[data-testid="keyBindingButton"]')
        .should("contain.text", "Click to set key")
        .click();

      cy.get('[data-testid="keyBindingButton"]')
        .should("contain.text", "Press a key...");

      cy.get("body").type("k");

      cy.get('[data-testid="keyBindingButton"]')
        .should("contain.text", "k");
    });

    it("allows selecting individual joints", () => {
      cy.get('[data-testid="fullBodyCheckbox"]')
        .should("be.checked")
        .uncheck();

      cy.get('[data-testid="jointCheckbox-11"]')
        .check()
        .should("be.checked");

      cy.get('[data-testid="jointCheckbox-13"]')
        .check()
        .should("be.checked");

      cy.get('[data-testid="detectionGroupCount-left_upper"]')
        .should("contain.text", "2/");
    });

    it("allows selecting an entire limb group", () => {
      cy.get('[data-testid="fullBodyCheckbox"]').uncheck();

      cy.get('[data-testid="selectAllGroup-left_upper"]')
        .check()
        .should("be.checked");

      cy.get('[data-testid="detectionGroup-left_upper"]')
        .find('input[type="checkbox"]')
        .should("be.checked");

      cy.get('[data-testid="detectionGroupCount-left_upper"]')
        .invoke("text")
        .should("match", /^(\d+)\/\1/);

      // Check that all the individual joints within the selected all detection group are all checked
      cy.get('[data-testid="detectionGroup-left_upper"]')
        .find('[data-testid^="jointCheckbox-"]')
        .each(($checkbox) => {
          cy.wrap($checkbox).should("be.checked");
        });
    });

    it("shows and updates sensitivity sliders", () => {
      // Verify the slider default values
      cy.get('[data-testid="jointAngleToleranceSlider"]')
        .should("have.value", "25");
      cy.get('[data-testid="minMatchRatioSlider"]')
        .should("have.value", "0.8");
      cy.get('[data-testid="holdDurationSlider"]')
        .should("have.value", "0");

      // Update slider values
      setSliderValue("jointAngleToleranceSlider", 30);
      setSliderValue("minMatchRatioSlider", 0.9);
      setSliderValue("holdDurationSlider", 2);

      // Verify updated slider values
      cy.get('[data-testid="jointAngleToleranceSlider"]')
        .should("have.value", "30");
      cy.get('[data-testid="minMatchRatioSlider"]')
        .should("have.value", "0.9");
      cy.get('[data-testid="holdDurationSlider"]')
        .should("have.value", "2");
    });

    it("allows select and unselect start pose option", () => {
      addNewExercise("defaultPose", "k")
      // Start pose is checked by default & can be unchecked
      cy.get('[data-testid="addNewExerciseStartPoseCheckbox"]')
        .should("be.checked")
        .uncheck();
    });

    // Create and saves a default exercise (with start pose)
    it("creates and saves a new exercise", () => {
      addNewExercise("defaultPose", "k")

      // Start calibration
      cy.get('[data-testid="startCalibrationButton"]').click();
      cy.location("pathname").should("include", "/calibration");

      cy.get('[data-testid="captureNowButton"]').click();
      cy.get('[data-testid="captureCompletedText"]').should("contain.text", "Start Pose Recording Completed!");
      cy.get('[data-testid="redoStartPoseButton"]').should("be.visible").click();

      cy.get('[data-testid="threeSecsTimerButton"]').click();
      cy.get('[data-testid="captureCompletedText"]', { timeout: 4000 }).should("contain.text", "Start Pose Recording Completed!");
      // Save exercise button should not exist until all recordings are done
      cy.get('[data-testid="saveExerciseButton"]').should("not.exist");
      cy.get('[data-testid="continueToTargetPoseButton"]').should("be.visible").click();

      cy.get('[data-testid="fiveSecsTimerButton"]').click();
      cy.get('[data-testid="captureCompletedText"]', { timeout: 6000 }).should("contain.text", "Target Pose Recording Completed!");
      cy.get('[data-testid="redoTargetPoseButton"]').should("be.visible").click();

      cy.get('[data-testid="tenSecsTimerButton"]').click();
      cy.get('[data-testid="captureCompletedText"]', { timeout: 11000 }).should("contain.text", "Target Pose Recording Completed!");
      cy.get('[data-testid="saveExerciseButton"]').should("be.visible").click();

      cy.location("pathname").should("match", /^\/patient\/[^/]+$/);
      verifyExerciseCard("defaultPose", "k")
    });
  });
});

describe("Edit existing exercise", () => {

  beforeEach(() => {
    clearPatientDatabase()
    cy.visit("http://localhost:5173/");
    cy.get('[data-testid="goToDashboardButtonFromWelcomePage"]').click();

    createPatient();
    cy.get('[data-testid="patientCard-12345"]').click()
    createExercise();

    // Enter edit exercise page for the existing defaultPose
    cy.get(`[data-testid="exerciseCard-defaultPose"]`)
    cy.get(`[data-testid="editExerciseButton-defaultPose"]`).should("be.visible").click()
    cy.location("pathname").should("include", "/editExercise");
  })

  it("edit exercise page should contain the existing exercise details", () => {
    cy.get('[data-testid="editNewExerciseContextTitle"]').should("contain.text", "Vanessa Huang | defaultPose");

    cy.get('[data-testid="editExerciseNameInput"]').should("have.value", "defaultPose");
    cy.get('[data-testid="editExerciseKeyBindingButton"]').should("contain.text", "k");

    // Should contain a start pose image
    cy.get('[data-testid="startPoseImage"]')
      .should("exist")
      .and("be.visible")
      .and("have.attr", "src")
      .and("not.be.empty");

    // Should contain a target pose image
    cy.get('[data-testid="targetPoseImage"]')
      .should("exist")
      .and("be.visible")
      .and("have.attr", "src")
      .and("not.be.empty");

    // Start pose option should be checked
    cy.get('[data-testid="editExerciseStartPoseCheckbox"]').should("be.checked");

    // Verify the default sensitivity threshold values
    cy.get('[data-testid="jointAngleToleranceSlider"]')
      .should("have.value", "25");

    cy.get('[data-testid="minMatchRatioSlider"]')
      .should("have.value", "0.8");

    cy.get('[data-testid="holdDurationSlider"]')
      .should("have.value", "0");
  });

  it("edit existing exercise name, key binding and sensitivity thresholds", () => {
    // Update exercise name
    cy.get('[data-testid="editExerciseNameInput"]').click().clear().type("defaultPoseEdited")
    // The pose name in the context title should be updated in real time
    cy.get('[data-testid="editNewExerciseContextTitle"]').should("contain.text", "defaultPoseEdited");

    // Update key binding
    cy.get('[data-testid="editExerciseKeyBindingButton"]').click();
    cy.get("body").type("n");

    setSliderValue("jointAngleToleranceSlider", 40);
    setSliderValue("minMatchRatioSlider", 0.9);
    setSliderValue("holdDurationSlider", 2);

    // Can save edits right away if only exercise name, key binding and sensitivity thresholds are edited
    cy.get('[data-testid="saveEditsButton"]').click();

    // User will be returned back to the patient detail page
    cy.location("pathname").should("match", /^\/patient\/[^/]+$/);
    // Verify edited exercise name and key binding in the exercise mapping list
    verifyExerciseCard("defaultPoseEdited", "n")

    // Verify that the sensitivity thresholds are actually updated by first re-entering the edit page
    cy.get(`[data-testid="editExerciseButton-defaultPoseEdited"]`).should("be.visible").click()

    // Verify the edited sensitivity threshold values
    cy.get('[data-testid="jointAngleToleranceSlider"]')
      .should("have.value", "40");

    cy.get('[data-testid="minMatchRatioSlider"]')
      .should("have.value", "0.9");

    cy.get('[data-testid="holdDurationSlider"]')
      .should("have.value", "2");

    // Verify that calibration images should still exist ie. placeholder should not exist
    cy.get('[data-testid="startPoseImagePlaceholder"]').should("not.exist");
    cy.get('[data-testid="targetPoseImagePlaceholder"]').should("not.exist");
  });

  it("edit existing exercise- uncheck start pose option", () => {
    cy.get('[data-testid="editExerciseStartPoseCheckbox"]')
      .should("be.visible")
      .and("be.checked");

    // Uncheck start pose checkbox
    cy.get('[data-testid="editExerciseStartPoseCheckbox"]')
      .uncheck()

    // Redo calibration because start pose is now unchecked
    cy.get('[data-testid="redoCalibrationButton"]').click();
    cy.location("pathname").should("include", "/calibration");

    cy.contains("Choose a timer to capture the target pose")
      .should("be.visible");

    cy.get('[data-testid="captureNowButton"]').click();
    cy.get('[data-testid="captureCompletedText"]').should("contain.text", "Target Pose Recording Completed!");

    cy.get('[data-testid="redoTargetPoseButton"]').should("be.visible")
    // Save exercise button should exist since only one recording (target pose) is required
    cy.get('[data-testid="saveExerciseButton"]').should("be.visible").click();

    // Completed re-calibration modal should pop up
    cy.get('[data-testid="recalibrationCompleteModal"]').should("be.visible")
    cy.get('[data-testid="recalibrationCompleteModalCloseButton"]').should("be.visible").click();

    // Back to the edit exercise page
    cy.location("pathname").should("include", "/editExercise");

    // Verify that start pose checkbox should not be checked
    cy.get('[data-testid="editExerciseStartPoseCheckbox"]')
      .should("not.be.checked");

    // Start pose should be empty
    cy.get('[data-testid="startPoseImagePlaceholder"]')
      .should("be.visible")
      .and("have.text", "Not recorded");

    cy.get('[data-testid="startPoseImage"]').should("not.exist");

    // Target pose should contain an image
    cy.get('[data-testid="targetPoseImage"]')
      .should("exist")
      .and("be.visible")
      .and("have.attr", "src")
      .and("not.be.empty");
  });

  it("edit existing exercise- update detection area checkboxes", () => {
    // Deselect full body checkbox
    cy.get('[data-testid="fullBodyCheckbox"]')
      .should("be.checked")
      .uncheck();

    // Select left upper detection group
    cy.get('[data-testid="selectAllGroup-left_upper"]').check()

    // Redo calibration since now detection area is adjusted
    cy.get('[data-testid="redoCalibrationButton"]').click();
    cy.get('[data-testid="captureNowButton"]').click();
    cy.get('[data-testid="continueToTargetPoseButton"]').should("be.visible").click();
    cy.get('[data-testid="captureNowButton"]').click();
    cy.get('[data-testid="saveExerciseButton"]').should("be.visible").click();
    cy.get('[data-testid="recalibrationCompleteModalCloseButton"]').should("be.visible").click();

    // Verify the checkbox status after re-calibration
    cy.get('[data-testid="fullBodyCheckbox"]')
      .should("not.be.checked");

    cy.get('[data-testid="selectAllGroup-left_upper"]')
      .should("be.checked")

    // Other detection groups should not be checked
    cy.get('[data-testid="selectAllGroup-left_lower"]')
      .should("not.be.checked");
    cy.get('[data-testid="selectAllGroup-right_upper"]')
      .should("not.be.checked");
    cy.get('[data-testid="selectAllGroup-right_lower"]')
      .should("not.be.checked");
  });
});

describe("Delete existing exercise", () => {
  beforeEach(() => {
    clearPatientDatabase()
    cy.visit("http://localhost:5173/");
    cy.get('[data-testid="goToDashboardButtonFromWelcomePage"]').click();

    createPatient();
    cy.get('[data-testid="patientCard-12345"]').click()
    createExercise();

    cy.get(`[data-testid="exerciseCard-defaultPose"]`)
    cy.get(`[data-testid="deleteExerciseButton-defaultPose"]`).should("be.visible").click()


    cy.get('[data-testid="deleteModal"]').should("be.visible");
    cy.get('[data-testid="deleteModalText"]').should("contain.text", "defaultPose");
  });

  it("delete existing exercise (confirm button is pressed)", () => {
    // Delete exercise
    cy.get('[data-testid="deleteModalConfirmButton"]').click();

    // Exercise should not exist in the exercise mapping list
    cy.get(`[data-testid="exerciseCard-defaultPose"]`).should("not.exist")
  });

  it("delete existing exercise (cancel button is pressed)", () => {
    // Cancel delete exercise
    cy.get('[data-testid="deleteModalCancelButton"]').click();

    // Exercise should not exist in the exercise mapping list
    cy.get(`[data-testid="exerciseCard-defaultPose"]`).should("be.visible")
  });
});