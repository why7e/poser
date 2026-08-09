import { addNewExercise } from "../support/helpers";

describe("User Guide Page", () => {
    beforeEach(() => {
        cy.visit("http://localhost:5173/");
        cy.location("pathname").should("eq", "/");
        cy.get("body").should("contain.text", "User Guide");
        cy.get('[data-testid="goToUserGuideButtonFromWelcomePage"]').click();
        cy.location("pathname").should("eq", "/guide");
    });

    it("the sidebar is displayed by default", () => {
        cy.get('[data-testid="sidebarToggleButton"]')
            .should("be.visible")
            .and("contain", "Hide Sidebar");
        cy.get('[data-testid="userGuideSideBar"]')
            .should("be.visible")
    });

    it("should hide and show the sidebar with the toggle button", () => {
        cy.get('[data-testid="sidebarToggleButton"]').click();

        cy.get('[data-testid="sidebarToggleButton"]')
            .should("contain", "Show Sidebar");

        cy.get('[data-testid="userGuideSideBar"]')
            .should("not.exist")

        cy.get('[data-testid="sidebarToggleButton"]').click();

        cy.get('[data-testid="sidebarToggleButton"]')
            .should("contain", "Hide Sidebar");

        cy.get('[data-testid="userGuideSideBar"]')
            .should("be.visible")
    });

    it("should navigate back to welcome page with 'Back to Home' button", () => {
        cy.get('[data-testid="backToHomeButton"]').click();

        cy.location("pathname").should("eq", "/");
    });

    it("should navigate to dashboard with 'Go to Dashboard' button", () => {
        cy.get('[data-testid="goToDashboardButton"]').click();
        cy.location("pathname").should("eq", "/dashboard");
    });

    it("user guide is accessible from all page and can return to the previous page", () => {
        // Access user guide from Dashboard
        cy.get('[data-testid="goToDashboardButton"]').click();
        createPatient();
        cy.get('[data-testid="userGuideIconButton"]').click();
        cy.location("pathname").should("eq", "/guide");

        // Access user guide from Patient Details Page
        cy.get('[data-testid="goToDashboardButton"]').click();
        cy.get('[data-testid="patientCard-12345"]').click()
        cy.location("pathname").should("include", "/patient/");
        cy.get('[data-testid="userGuideIconButton"]').click();
        cy.location("pathname").should("eq", "/guide");

        // Access user guide from Add New Exercise Page
        cy.get('[data-testid="goToDashboardButton"]').click();
        cy.get('[data-testid="patientCard-12345"]').click()
        cy.get('[data-testid="addNewExerciseButton"]').click();
        cy.get('[data-testid="userGuideIconButton"]').click();
        cy.location("pathname").should("eq", "/guide");

        // Return to Add New Exercise Page with the back button in user guide page
        cy.get('[data-testid="userGuideBackButton"]').click();

        addNewExercise()
        cy.get('[data-testid="startCalibrationButton"]').click();
        cy.location("pathname").should("include", "/calibration");

        // Access user guide from Calibration Page (start pose)
        cy.get('[data-testid="userGuideIconButton"]').click();
        cy.location("pathname").should("eq", "/guide");

        // Return to Calibration Page (start pose) with the back button in user guide page
        cy.get('[data-testid="userGuideBackButton"]').click();

        cy.get('[data-testid="captureNowButton"]').click();
        // Access user guide from start pose completed page
        cy.get('[data-testid="userGuideIconButton"]').click();
        cy.location("pathname").should("eq", "/guide");

        // Return to Start Pose Recording Completed page
        cy.get('[data-testid="userGuideBackButton"]').click();
        cy.get('[data-testid="captureCompletedText"]')
            .should("contain.text", "Start Pose Recording Completed!");
        cy.get('[data-testid="continueToTargetPoseButton"]').click();

        // Access user guide from Calibration Page (target pose)
        cy.get('[data-testid="userGuideIconButton"]').click();
        cy.location("pathname").should("eq", "/guide");

        cy.get('[data-testid="captureNowButton"]').click();

        // Access user guide from Target Pose Recording Completed page
        cy.get('[data-testid="userGuideIconButton"]').click();
        cy.location("pathname").should("eq", "/guide");

        // Return to Target Pose Recording Completed page
        cy.get('[data-testid="userGuideBackButton"]').click();
        cy.get('[data-testid="captureCompletedText"]')
            .should("contain.text", "Target Pose Recording Completed!");
        
        cy.get('[data-testid="saveExerciseButton"]').click();

        cy.get(`[data-testid="editExerciseButton-defaultPose"]`).should("be.visible").click()
        cy.location("pathname").should("include", "/editExercise");

        // Access user guide from Edit Exercise Page
        cy.get('[data-testid="userGuideIconButton"]').click();
        cy.location("pathname").should("eq", "/guide");

        // Return to Edit Exercise Page
        cy.get('[data-testid="userGuideBackButton"]').click();
        cy.location("pathname").should("include", "/editExercise");

    });
});