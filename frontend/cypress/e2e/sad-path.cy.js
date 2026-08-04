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

// describe("Create patient validation", () => {
//     beforeEach(() => {
//         clearPatientDatabase()
//         cy.visit("http://localhost:5173/");

//         cy.get(
//             '[data-testid="goToDashboardButtonFromWelcomePage"]'
//         ).click();
//     });

//     it("shows validation errors when required inputs are missing", () => {
//         cy.get('[data-testid="onboardNewPatientButton"]').click();
//         cy.get('[data-testid="onboardNewPatientModal"]').should("be.visible");

//         cy.get('[data-testid="onboardNewPatientModalSubmit"]').click();

//         // Modal stays open because validation failed.
//         cy.get('[data-testid="onboardNewPatientModal"]')
//             .should("be.visible");

//         cy.get('[data-testid="onboardNewPatientFirstNameError"]')
//             .should("be.visible").should("contain.text", "First name is required");

//         cy.get('[data-testid="onboardNewPatientLastNameError"]')
//             .should("be.visible").should("contain.text", "Last name is required");;

//         cy.get('[data-testid="onboardNewPatientMRNError"]')
//             .should("be.visible").should("contain.text", "MRN is required");

//         cy.get('[data-testid="onboardNewPatientBirthdayError"]')
//             .should("be.visible").should("contain.text", "Date of birth is required");

//         cy.get('[data-testid="onboardNewPatientGenderError"]')
//             .should("be.visible").should("contain.text", "Gender is required");

//         cy.get(
//             '[data-testid="onboardNewPatientRehabTypeError"]'
//         ).should("be.visible").should("contain.text", "Rehabilitation type is required");
//     });

//     it("only shows errors for fields that are still missing", () => {
//         cy.get('[data-testid="onboardNewPatientButton"]').click();
//         cy.get('[data-testid="onboardNewPatientModal"]').should("be.visible");

//         cy.get('[data-testid="onboardNewPatientFirstNameInput"]')
//             .type("Vanessa");

//         cy.get('[data-testid="onboardNewPatientLastNameInput"]')
//             .type("Huang");

//         cy.get('[data-testid="onboardNewPatientModalSubmit"]').click();

//         cy.get('[data-testid="onboardNewPatientFirstNameError"]')
//             .should("not.exist");

//         cy.get('[data-testid="onboardNewPatientLastNameError"]')
//             .should("not.exist");

//         cy.get('[data-testid="onboardNewPatientMRNError"]')
//             .should("be.visible").should("contain.text", "MRN is required");

//         cy.get('[data-testid="onboardNewPatientBirthdayError"]')
//             .should("be.visible").should("contain.text", "Date of birth is required");

//         cy.get('[data-testid="onboardNewPatientGenderError"]')
//             .should("be.visible").should("contain.text", "Gender is required");

//         cy.get(
//             '[data-testid="onboardNewPatientRehabTypeError"]'
//         ).should("be.visible").should("contain.text", "Rehabilitation type is required");
//     });

//     it("triggers error if duplicated MRN is inputted", () => {
//         createPatient()
//         createPatient()

//         cy.get('[data-testid="onboardNewPatientSubmitError"]')
//             .should("be.visible").should("contain.text", "12345 already assigned to Patient Vanessa Huang");
//     });

//     it("pressing cancel when creating a patient profile won't actually create a patient", () => {
//         cy.get('[data-testid="onboardNewPatientButton"]').click();
//         cy.get('[data-testid="onboardNewPatientModal"]').should("be.visible");

//         cy.get('[data-testid="onboardNewPatientModalCancel"]').click();

//         cy.get('[data-testid="onboardNewPatientModal"]').should("not.exist");

//         // Should have no patients
//         cy.get('[data-testid^="patientCard-"]').should("have.length", 0);
//     });
// });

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
