export const clearPatientDatabase = () => {
    cy.request("GET", "http://localhost:8000/patients").then((res) => {
        res.body.patients.forEach((patient) => {
            cy.request(
                "DELETE",
                `http://localhost:8000/patients/${encodeURIComponent(patient.patient_id)}`
            );
        });
    });
}

export const fillInOnboardingForm = () => {
    // Check if add new patient modal is displayed
    cy.get('[data-testid="onboardNewPatientModal"]').should("be.visible");

    cy.get('[data-testid="onboardNewPatientFirstNameInput"]').type('Vanessa');
    cy.get('[data-testid="onboardNewPatientLastNameInput"]').type('Huang');
    cy.get('[data-testid="onboardNewPatientMRNInput"]').type('12345');
    cy.get('[data-testid="onboardNewPatientBirthdayInput"]').type('2004-10-20');
    cy.get('[data-testid="onboardNewPatientGenderSelect"]').select("Female")
    cy.get('[data-testid="onboardNewPatientRehabilitationTypeSelect"]').select("Sports")
    cy.get('[data-testid="onboardNewPatientPhotoUpload"]').selectFile("cypress/fixtures/patient.jpg");

    cy.get('img[alt="Patient profile preview"]').should("be.visible");
    cy.contains("Change Photo").should("be.visible");
    cy.contains("Remove").should("be.visible");

    cy.get('[data-testid="onboardNewPatientModalSubmit"]').click();
}


export const createPatient = () => {
    // Onboard new patient
    cy.get('[data-testid="onboardNewPatientButtonGridView"]').click();
    fillInOnboardingForm();
}

export const deletePatient = () => {
    // Delete patient
    cy.get('[data-testid="deletePatientModal"]').should("be.visible");
    cy.get('[data-testid="confirmDeletePatientButton"]').click();
    cy.get('[data-testid="deletePatientModal"]').should("not.exist");
}

export const editPatientDetails = () => {
    // Delete patient
    cy.get('[data-testid="editPatientDetailsModal"]').should("be.visible");

    cy.get('[data-testid="editPatientFirstNameInput"]').clear().type('VanessaNew');
    cy.get('[data-testid="editPatientLastNameInput"]').clear().type('HuangNew');
    cy.get('[data-testid="editPatientMRNInput"]').clear().type('123456');
    cy.get('[data-testid="editPatientBirthdayInput"]').clear().type('2004-10-21');
    cy.get('[data-testid="editPatientGenderSelect"]').select("Other")
    cy.get('[data-testid="editPatientRehabilitationTypeSelect"]').select("Pediatric")
    cy.get('[data-testid="editPatientPhotoUpload"]').selectFile("cypress/fixtures/patient1.jpg");

    cy.get('[data-testid="confirmEditPatientDetailsButton"]').click();
    cy.get('[data-testid="editPatientDetailsModal"]').should("not.exist");
}

export const addNewExercise = (
    name,
    key,
) => {
    cy.get('[data-testid="addNewExerciseNameInput"]')
        .clear()
        .type(name);

    cy.get('[data-testid="keyBindingButton"]').click();
    cy.get("body").type(key);

    cy.get('[data-testid="keyBindingButton"]')
        .invoke("text")
        .should("match", new RegExp(key, "i"));
};

export const completeCalibration = () => {
    cy.get('[data-testid="startCalibrationButton"]')
        .should("be.enabled")
        .click();

    cy.location("pathname").should("eq", "/calibration");

    cy.get('[data-testid="captureNowButton"]').click();

    cy.get('[data-testid="captureCompletedText"]', { timeout: 1000 })
        .should("contain.text", "Start Pose Recording Completed!");

    cy.get('[data-testid="continueToTargetPoseButton"]').click();

    cy.get('[data-testid="captureNowButton"]').click();

    cy.get('[data-testid="captureCompletedText"]', { timeout: 1000 })
        .should("contain.text", "Target Pose Recording Completed!");

    cy.get('[data-testid="saveExerciseButton"]').click();

    // Back to patient details page after saving exercise
    cy.location("pathname").should("match", /^\/patient\/[^/]+$/);
};

export const verifyExerciseCard = (name, key) => {
    // An exercise named '_name_' should be visible in the patient exercise list
    cy.get(`[data-testid="exerciseCard-${name}"]`)
        .should("be.visible")
        .within(() => {
            cy.get(`[data-testid="exerciseName-${name}"]`)
                .should("be.visible")
                .and("contain.text", name);

            // Key binding in the exercise card should match (case-insensitive)
            cy.get(`[data-testid="exerciseKey-${name}"]`)
                .invoke("text")
                .should("match", new RegExp(`key:\\s*${key}`, "i"));
        });
};

export const createExercise = ({
    name = "defaultPose",
    key = "k",
} = {}) => {
    cy.get('[data-testid="addNewExerciseButton"]').click();

    cy.location("pathname")
        .should("match", /^\/patient\/[^/]+\/exercises\/new$/);

    addNewExercise(name, key);

    completeCalibration();

    verifyExerciseCard(name, key);
};

export function setSliderValue(testId, value) {
    cy.get(`[data-testid="${testId}"]`).then(($input) => {
        const input = $input[0];

        const valueSetter = Object.getOwnPropertyDescriptor(
            HTMLInputElement.prototype,
            "value"
        ).set;

        valueSetter.call(input, String(value));

        input.dispatchEvent(
            new Event("input", {
                bubbles: true,
            })
        );

        input.dispatchEvent(
            new Event("change", {
                bubbles: true,
            })
        );
    });

    cy.get(`[data-testid="${testId}"]`).should(
        "have.value",
        String(value)
    );
}