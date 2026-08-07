import {
    clearPatientDatabase,
    createPatient,
    deletePatient,
    editPatientDetails,
    addNewExercise,
    completeCalibration,
    verifyExerciseCard,
    createExercise
} from "../support/helpers";

describe("Create patient validation", () => {
    beforeEach(() => {
        clearPatientDatabase()
        cy.visit("http://localhost:5173/");

        cy.get(
            '[data-testid="goToDashboardButtonFromWelcomePage"]'
        ).click();
    });

    it("shows validation errors when required inputs are missing", () => {
        cy.get('[data-testid="onboardNewPatientButton"]').click();
        cy.get('[data-testid="onboardNewPatientModal"]').should("be.visible");

        cy.get('[data-testid="onboardNewPatientModalSubmit"]').click();

        // Modal stays open because validation failed.
        cy.get('[data-testid="onboardNewPatientModal"]')
            .should("be.visible");

        cy.get('[data-testid="onboardNewPatientFirstNameError"]')
            .should("be.visible").should("contain.text", "First name is required");

        cy.get('[data-testid="onboardNewPatientLastNameError"]')
            .should("be.visible").should("contain.text", "Last name is required");;

        cy.get('[data-testid="onboardNewPatientMRNError"]')
            .should("be.visible").should("contain.text", "MRN is required");

        cy.get('[data-testid="onboardNewPatientBirthdayError"]')
            .should("be.visible").should("contain.text", "Date of birth is required");

        cy.get('[data-testid="onboardNewPatientGenderError"]')
            .should("be.visible").should("contain.text", "Gender is required");

        cy.get(
            '[data-testid="onboardNewPatientRehabTypeError"]'
        ).should("be.visible").should("contain.text", "Rehabilitation type is required");
    });

    it("only shows errors for fields that are still missing", () => {
        cy.get('[data-testid="onboardNewPatientButton"]').click();
        cy.get('[data-testid="onboardNewPatientModal"]').should("be.visible");

        cy.get('[data-testid="onboardNewPatientFirstNameInput"]')
            .type("Vanessa");

        cy.get('[data-testid="onboardNewPatientLastNameInput"]')
            .type("Huang");

        cy.get('[data-testid="onboardNewPatientModalSubmit"]').click();

        cy.get('[data-testid="onboardNewPatientFirstNameError"]')
            .should("not.exist");

        cy.get('[data-testid="onboardNewPatientLastNameError"]')
            .should("not.exist");

        cy.get('[data-testid="onboardNewPatientMRNError"]')
            .should("be.visible").should("contain.text", "MRN is required");

        cy.get('[data-testid="onboardNewPatientBirthdayError"]')
            .should("be.visible").should("contain.text", "Date of birth is required");

        cy.get('[data-testid="onboardNewPatientGenderError"]')
            .should("be.visible").should("contain.text", "Gender is required");

        cy.get(
            '[data-testid="onboardNewPatientRehabTypeError"]'
        ).should("be.visible").should("contain.text", "Rehabilitation type is required");
    });

    it("triggers error if duplicated MRN is inputted", () => {
        createPatient()
        createPatient()

        cy.get('[data-testid="onboardNewPatientSubmitError"]')
            .should("be.visible").should("contain.text", "12345 already assigned to Patient Vanessa Huang");
    });

    it("pressing cancel when creating a patient profile won't actually create a patient", () => {
        cy.get('[data-testid="onboardNewPatientButton"]').click();
        cy.get('[data-testid="onboardNewPatientModal"]').should("be.visible");

        cy.get('[data-testid="onboardNewPatientModalCancel"]').click();

        cy.get('[data-testid="onboardNewPatientModal"]').should("not.exist");

        // Should have no patients
        cy.get('[data-testid^="patientCard-"]').should("have.length", 0);
    });
});

describe("Edit patient details validation", () => {
    beforeEach(() => {
        clearPatientDatabase()
        cy.visit("http://localhost:5173/");

        cy.get('[data-testid="goToDashboardButtonFromWelcomePage"]').click();
        createPatient()

        cy.get('[data-testid="patientMoreActionsButton"]').click();
        cy.get('[data-testid="editPatientDetailsMenuButton"]').click();
    });

    it("edited DOB cannot be in the future (same logic can be applied to add patient)", () => {
        cy.get('[data-testid="editPatientBirthdayInput"]').type('2028-10-20');
        cy.get('[data-testid="confirmEditPatientDetailsButton"]').click();
        cy.get('[data-testid="editPatientBirthdayError"]')
            .should("be.visible").should("contain.text", "Date of birth cannot be in the future");
        cy.get('[data-testid="editPatientDetailsModal"]').should("be.visible");

    });

    it("edited first name can only contain letters (same logic can be applied to add patient)", () => {
         cy.get('[data-testid="editPatientFirstNameInput"]').clear().type('Vanessa1');
         cy.get('[data-testid="editPatientLastNameInput"]').clear().type('Huang1');
        cy.get('[data-testid="confirmEditPatientDetailsButton"]').click();
        cy.get('[data-testid="editPatientFirstNameError"]')
            .should("be.visible").should("contain.text", "First name can only contain letters");

                cy.get('[data-testid="editPatientLastNameError"]')
            .should("be.visible").should("contain.text", "Last name can only contain letters");
        cy.get('[data-testid="editPatientDetailsModal"]').should("be.visible");

    });

    it("pressing cancel when editing a patient profile does not save any changes", () => {
        cy.get('[data-testid="editPatientFirstNameInput"]').clear().type('VanessaNew');
        cy.get('[data-testid="cancelEditPatientDetailsButton"]').click();

        cy.get('[data-testid="editPatientDetailsModal"]').should("not.exist");

        // Should have no patients
        cy.get('[data-testid="editPatientDetailsModal"]').should("not.exist");

        // Patient detail should remain the same
        cy.get('[data-testid="patientCard-12345"]')
        .within(() => {
            cy.get('[data-testid="patientNameGrid-12345"]').should("be.visible").and("contain.text", "Vanessa Huang");
        });
    });
});

describe("Delete patient (Cancel)", () => {
    it("Pressing cancel when deleting a patient won't actually delete the patient", () => {
        clearPatientDatabase()
        cy.visit("http://localhost:5173/");

        cy.get('[data-testid="goToDashboardButtonFromWelcomePage"]').click();
        createPatient()

        cy.get('[data-testid="patientMoreActionsButton"]').click();
        cy.get('[data-testid="deletePatientMenuButton"]').click();
        cy.get('[data-testid="cancelDeletePatientButton"]').click();

        // Patient should still exist
        cy.get('[data-testid^="patientCard-"]').should("have.length", 1);
        })
});


describe("Add new exercise validation", () => {
    beforeEach(() => {
        clearPatientDatabase()
        cy.visit("http://localhost:5173/");

        cy.get('[data-testid="goToDashboardButtonFromWelcomePage"]').click();
        createPatient()
        cy.get('[data-testid="patientCard-12345"]').click()
        cy.location("pathname").should("include", "/patient/");
    });

    it("start calibration without inputting exercise should trigger an error", () => {
        cy.get('[data-testid="addNewExerciseButton"]').click();
        cy.get('[data-testid="startCalibrationButton"]').click();

        cy.get('[data-testid="errorMessagePopup"]').should("be.visible");
        cy.get('[data-testid="errorMessagePopupText"]')
            .should("contain.text", "Please enter an exercise name.");

        // Error pop up message should disappear after clicking the close button
        cy.get('[data-testid="dismissMessageButton"]').click();
        cy.get('[data-testid="errorMessagePopup"]').should("not.exist");

        cy.get('[data-testid="addNewExerciseNameInput"]').type("defaultPose");
        cy.get('[data-testid="startCalibrationButton"]').click();

        cy.get('[data-testid="errorMessagePopup"]').should("be.visible");
        cy.get('[data-testid="errorMessagePopupText"]')
            .should("contain.text", "Please assign a key.");

    });

    it("start calibration without assigning a key should trigger an error", () => {
        cy.get('[data-testid="addNewExerciseButton"]').click();
        cy.get('[data-testid="addNewExerciseNameInput"]').type("defaultPose");
        cy.get('[data-testid="startCalibrationButton"]').click();

        cy.get('[data-testid="errorMessagePopup"]').should("be.visible");
        cy.get('[data-testid="errorMessagePopupText"]')
            .should("contain.text", "Please assign a key.");

    });

    it("start calibration without selecting at least two joints should trigger an error", () => {
        cy.get('[data-testid="addNewExerciseButton"]').click();
        cy.get('[data-testid="addNewExerciseNameInput"]').type("defaultPose");
        cy.get('[data-testid="keyBindingButton"]').click();
        cy.get("body").type("k");

        // Having no joints selected should trigger an error
        cy.get('[data-testid="fullBodyCheckbox"]').uncheck();

        cy.get('[data-testid="startCalibrationButton"]').click();

        cy.get('[data-testid="errorMessagePopup"]').should("be.visible");
        cy.get('[data-testid="errorMessagePopupText"]')
            .should("contain.text", "Please select at least two joints.");

        // Only selecting one joint checkbox should also trigger an error
        cy.get('[data-testid="jointCheckbox-11"]').check()
        cy.get('[data-testid="startCalibrationButton"]').click();

        cy.get('[data-testid="errorMessagePopup"]').should("be.visible");
        cy.get('[data-testid="errorMessagePopupText"]')
            .should("contain.text", "Please select at least two joints.");

    });

    it("when the selected joints don't form any connected joints should trigger an error", () => {
        cy.get('[data-testid="addNewExerciseButton"]').click();
        cy.get('[data-testid="addNewExerciseNameInput"]').type("defaultPose");
        cy.get('[data-testid="keyBindingButton"]').click();
        cy.get("body").type("k");

        cy.get('[data-testid="fullBodyCheckbox"]').uncheck();
        // Selected two unconnected joints
        cy.get('[data-testid="jointCheckbox-11"]').check()
        cy.get('[data-testid="jointCheckbox-30"]').check()

        cy.get('[data-testid="startCalibrationButton"]').click();

        cy.get('[data-testid="errorMessagePopup"]').should("be.visible");
        cy.get('[data-testid="errorMessagePopupText"]')
            .should("contain.text", "The selected landmarks do not form any connected bones. Select at least two directly connected joints.");
    });

    it("if the inputted exercise name already exists, an overwrite modal should be displayed", () => {
        createExercise();
        cy.get('[data-testid="addNewExerciseButton"]').click();
        // Attempt to create an exercise with the same name as the existing one
        addNewExercise("defaultPose", "k")

        cy.get('[data-testid="startCalibrationButton"]').click();

        cy.get('[data-testid="overwriteExerciseModal"]').should("be.visible");
        cy.get('[data-testid="cancelOverwriteExerciseButton"]').click();

        cy.get('[data-testid="errorMessagePopup"]').should("be.visible");
        cy.get('[data-testid="errorMessagePopupText"]')
            .should("contain.text", "Please enter a different exercise name.");

        cy.get('[data-testid="startCalibrationButton"]').click();
        cy.get('[data-testid="confirmOverwriteExerciseButton"]').click();

        // Should go straight to calibration page once the exercise is overwritten
        cy.location("pathname").should("eq", "/calibration");
    });
});

describe("Edit exercise validation", () => {
    beforeEach(() => {
        clearPatientDatabase()
        cy.visit("http://localhost:5173/");

        cy.get('[data-testid="goToDashboardButtonFromWelcomePage"]').click();
        createPatient()
        cy.get('[data-testid="patientCard-12345"]').click()
        createExercise()
    });

    it("rename an exercise to an existing exercise name should trigger an error", () => {
        // Create a second exercise named "Pose2"
        cy.get('[data-testid="addNewExerciseButton"]').click();
        addNewExercise("Pose2", "n");
        completeCalibration();

        // Enter edit exercise page for the existing defaultPose
        cy.get(`[data-testid="exerciseCard-defaultPose"]`)
        cy.get(`[data-testid="editExerciseButton-defaultPose"]`).should("be.visible").click()
        cy.location("pathname").should("include", "/editExercise");

        // Attempt to update exercise name to an existing exercise name
        cy.get('[data-testid="editExerciseNameInput"]').click().clear().type("Pose2")
        cy.get('[data-testid="saveEditsButton"]').click();


        cy.get('[data-testid="editPageErrorMessagePopup"]').should("be.visible");
        cy.get('[data-testid="editPageErrorMessagePopupText"]')
            .should("contain.text", "An exercise with this name already exists.");

        // Error pop up message should disappear after clicking the close button
        cy.get('[data-testid="editPageDismissMessageButton"]').click();
        cy.get('[data-testid="editPageErrorMessagePopup"]').should("not.exist");
    });

    it("edited an exercise's start pose selection without recalibration should trigger an error", () => {
        cy.get(`[data-testid="exerciseCard-defaultPose"]`)
        cy.get(`[data-testid="editExerciseButton-defaultPose"]`).should("be.visible").click()
        cy.location("pathname").should("include", "/editExercise");

        cy.get('[data-testid="editExerciseStartPoseCheckbox"]')
            .should("be.visible")
            .and("be.checked");

        // Uncheck start pose checkbox
        cy.get('[data-testid="editExerciseStartPoseCheckbox"]')
            .uncheck()
            .should("not.be.checked");

        cy.get('[data-testid="saveEditsButton"]').click();

        cy.get('[data-testid="editPageErrorMessagePopup"]').should("be.visible");
        cy.get('[data-testid="editPageErrorMessagePopupText"]')
            .should("contain.text", "Start pose option changed. Redo calibration to update poses before saving.");
    });

    it("edited an exercise's individual joint selection without recalibration should trigger an error", () => {
        cy.get(`[data-testid="exerciseCard-defaultPose"]`)
        cy.get(`[data-testid="editExerciseButton-defaultPose"]`).should("be.visible").click()
        cy.location("pathname").should("include", "/editExercise");

        // Deselect full body checkbox
        cy.get('[data-testid="editFullBodyCheckbox"]').uncheck();

        // Select left upper detection group
        cy.get('[data-testid="editSelectAllGroup-left_upper"]').check()

        cy.get('[data-testid="saveEditsButton"]').click();

        cy.get('[data-testid="editPageErrorMessagePopup"]').should("be.visible");
        cy.get('[data-testid="editPageErrorMessagePopupText"]')
            .should("contain.text", "Joint selection changed. Redo calibration to re-record poses before saving.");
    });
});