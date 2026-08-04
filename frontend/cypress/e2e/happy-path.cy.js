const clearPatientDatabase = () => {
  cy.request("GET", "http://localhost:8000/patients").then((res) => {
    res.body.patients.forEach((patient) => {
      cy.request(
        "DELETE",
        `http://localhost:8000/patients/${encodeURIComponent(patient.patient_id)}`
      );
    });
  });
}
const createPatient = () => {
  // Onboard new patient
  cy.get('[data-testid="onboardNewPatientButton"]').click();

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

  // Add patient modal should not be opened at this stage
  cy.contains("h2", "Onboard New Patient").should("not.exist");
}

const deletePatient = () => {
  // Delete patient
  cy.get('[data-testid="deletePatientModal"]').should("be.visible");
  cy.get('[data-testid="confirmDeletePatientButton"]').click();
  cy.get('[data-testid="deletePatientModal"]').should("not.exist");
}

const editPatientDetails = () => {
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

describe("Create -> Delete patient (list/grid view)", () => {
  beforeEach(() => {
    clearPatientDatabase()
    // 1. Go to Dashboard from Welcome Page
    cy.visit("http://localhost:5173/");
    cy.location("pathname").should("eq", "/");
    cy.get("body").should("contain.text", "Go to Dashboard");
    cy.get('[data-testid="goToDashboardButtonFromWelcomePage"]').click();
    cy.location("pathname").should("eq", "/dashboard");

    createPatient();
  })
  it("deletes a patient from grid view", () => {
    // 3. Check if the newly created patient exists on the dashboard in grid view
    // Patient card should exist with patient name and type of rehab visible
    cy.get('[data-testid="patientCard-12345"]')
      .should("exist")
      .and("be.visible")
      .within(() => {
        cy.get('[data-testid="patientNameGrid-12345"]').should("be.visible").and("contain.text", "Vanessa Huang");
        cy.get('[data-testid="patientTypeGrid-12345"]').should("be.visible").and("contain.text", "Sports");
        // 4. Click on more actions -> Delete patient
        cy.get('[data-testid="patientMoreActionsButton"]').click();
        cy.get('[data-testid="deletePatientMenuButton"]')
          .should("be.visible")
          .click();
      });
    deletePatient();
    cy.get('[data-testid="patientCard-12345"]').should("not.exist");
  });

  it("deletes a patient from list view", () => {
    cy.get('[data-testid="patientViewSwitchToListButton"]').click();
    // 3. Check if the newly created patient exists on the dashboard in list view
    // Patient list should exist with patient name and type of rehab visible
    cy.get('[data-testid="patientList-12345"]')
      .should("exist")
      .and("be.visible")
      .within(() => {
        cy.get('[data-testid="patientFirstNameList-12345"]').should("be.visible").and("contain.text", "Vanessa");
        cy.get('[data-testid="patientLastNameList-12345"]').should("be.visible").and("contain.text", "Huang");
        cy.get('[data-testid="patientBirthdateList-12345"]').should("be.visible").and("contain.text", "2004-10-20");
        cy.get('[data-testid="patientMRNList-12345"]').should("be.visible").and("contain.text", "12345");
        cy.get('[data-testid="patientTypeList-12345"]').should("be.visible").and("contain.text", "Sports");
        cy.get('[data-testid="patientGenderList-12345"]').should("be.visible").and("contain.text", "F");
        // 4. Click on more actions -> Delete patient
        cy.get('[data-testid="patientMoreActionsButton"]').click();
        cy.get('[data-testid="deletePatientMenuButton"]')
          .should("be.visible")
          .click();
      });
    deletePatient();
    cy.get('[data-testid="patientList-12345"]').should("not.exist");
  });
});

describe("Create -> Edit patient details (list/grid view)", () => {
  beforeEach(() => {
    clearPatientDatabase()
    // 1. Go to Dashboard from Welcome Page
    cy.visit("http://localhost:5173/");
    cy.location("pathname").should("eq", "/");
    cy.get("body").should("contain.text", "Go to Dashboard");
    cy.get('[data-testid="goToDashboardButtonFromWelcomePage"]').click();
    cy.location("pathname").should("eq", "/dashboard");

    createPatient();
  })
  it("edits patient details from a grid view", () => {
    cy.get('[data-testid="patientCard-12345"]')
      .within(() => {
        cy.get('[data-testid="patientMoreActionsButton"]').click();
        cy.get('[data-testid="editPatientDetailsMenuButton"]')
          .should("be.visible")
          .click();
      });
    editPatientDetails();
    cy.get('[data-testid="patientCard-123456"]')
      .should("exist")
      .and("be.visible")
      .within(() => {
        cy.get('[data-testid="patientNameGrid-123456"]').should("be.visible").and("contain.text", "V. HuangNew");
        cy.get('[data-testid="patientTypeGrid-123456"]').should("be.visible").and("contain.text", "Pediatric");
      });
  });

  it("edits patient details from a list view", () => {
    cy.get('[data-testid="patientViewSwitchToListButton"]').click();
    cy.get('[data-testid="patientList-12345"]')
      .within(() => {
        // Click on more actions -> Edit patient
        cy.get('[data-testid="patientMoreActionsButton"]').click();
        cy.get('[data-testid="editPatientDetailsMenuButton"]')
          .should("be.visible")
          .click();
      });
    editPatientDetails();
    cy.get('[data-testid="patientList-123456"]')
      .should("exist")
      .and("be.visible")
      .within(() => {
        cy.get('[data-testid="patientFirstNameList-123456"]').should("be.visible").and("contain.text", "VanessaNew");
        cy.get('[data-testid="patientLastNameList-123456"]').should("be.visible").and("contain.text", "HuangNew");
        cy.get('[data-testid="patientBirthdateList-123456"]').should("be.visible").and("contain.text", "2004-10-21");
        cy.get('[data-testid="patientMRNList-123456"]').should("be.visible").and("contain.text", "123456");
        cy.get('[data-testid="patientTypeList-123456"]').should("be.visible").and("contain.text", "Pediatric");
        cy.get('[data-testid="patientGenderList-123456"]').should("be.visible").and("contain.text", "Other");
      });
  });
});