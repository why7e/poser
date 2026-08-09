import { addNewExercise } from "../support/helpers";

describe("User Guide- Page Navigation and Accessibility ", () => {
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

describe("User Guide- Sidebar Section Content", () => {
    beforeEach(() => {
        cy.visit("http://localhost:5173/");
        cy.get('[data-testid="goToUserGuideButtonFromWelcomePage"]').click();
    });

    describe("Managing Patient", () => {
        it("displays the correct Add Patient Record guide section when sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-add-patient-record"]').click();

            cy.location("search").should("include", "section=add-patient-record");

            cy.contains("Add Patient Record").should("be.visible");

            cy.contains(
                "Create a new patient profile from the dashboard"
            ).should("be.visible");

            cy.contains(
                'Click on "Onboard New Patient" on the Dashboard'
            ).should("be.visible");

            cy.contains("Fill in the Onboard Patient form")
                .should("be.visible");

            cy.contains(
                'Click "Add Patient" to save new profile'
            ).should("be.visible");
        });


        it("displays the correct Delete Patient Record guide section when sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-delete-patient-record"]').click();

            cy.location("search").should("include", "section=delete-patient-record");

            cy.contains("Delete Patient Record").should("be.visible");

            cy.contains(
                "Permanently remove a patient and their saved data in the dashboard"
            ).should("be.visible");

            cy.contains(
                'Click on ⋮ and select the "Delete Patient" option from the menu'
            ).should("be.visible");

            cy.contains(
                'Select "Confirm" to delete the selected patient'
            ).should("be.visible");
        });


        it("displays the correct Edit Patient Record guide section when sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-edit-patient-record"]').click();

            cy.location("search").should("include", "section=edit-patient-record");

            cy.contains("Edit Patient Record").should("be.visible");

            cy.contains(
                "Update an existing patient's personal details from the dashboard"
            ).should("be.visible");

            cy.contains(
                'Click on ⋮ and then select the "Edit Patient Details" option from the menu'
            ).should("be.visible");

            cy.contains(
                "Update the fields in the Edit Patient form"
            ).should("be.visible");

            cy.contains(
                "Click 'Save Changes' to save to the patient's profile"
            ).should("be.visible");
        });


        it("displays the correct View Full Patient Record guide section when sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-view-full-record"]').click();

            cy.location("search").should("include", "section=view-full-record");

            cy.contains("View Full Patient Record").should("be.visible");

            cy.contains(
                "Cross reference or audit patient's personal details and/or their previously saved exercise mappings"
            ).should("be.visible");

            cy.contains(
                "Click on the List View icon to view the patient's personal details"
            ).should("be.visible");

            cy.contains(
                "Click on the patient's card to view patient's details and exercise mappings"
            ).should("be.visible");
        });
    });

    describe("Calibration Wizard", () => {
        it("displays the correct Add New Exercise guide section when a sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-add-new-exercise"]').click();

            cy.location("search").should("include", "section=add-new-exercise");

            cy.contains("Add New Exercise").should("be.visible");

            cy.contains(
                "Create a new movement-to-key mapping for a patient from the dashboard page"
            ).should("be.visible");

            cy.contains('Click on the patient card in the Dashboard').should("be.visible");
            cy.contains('Click on "Add New Exercise"').should("be.visible");
            cy.contains("Name the Exercise").should("be.visible");
            cy.contains("Set the Key Binding by pressing a keyboard key").should("be.visible");
            cy.contains("Select the Detection Area").should("be.visible");
            cy.contains("Adjust Sensitivity Thresholds").should("be.visible");
            cy.contains("Pick Pose Options").should("be.visible");
            cy.contains('Click "Start Calibration" to move to pose capture').should("be.visible");
        });

        it("displays the correct Capturing Start Pose guide section when sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-start-pose"]').click();

            cy.location("search").should("include", "section=start-pose");

            cy.contains("Capturing Start Pose").should("be.visible");

            cy.contains(
                "Record the patient's resting position before the movement begins"
            ).should("be.visible");

            cy.contains("Position the patient in front of the webcam")
                .should("be.visible");

            cy.contains(
                'Click on "Capture Now" or a timer option to capture the start pose'
            ).should("be.visible");

            cy.contains(
                'Click "Continue..." to confirm the start pose or "Redo..." to recapture it'
            ).should("be.visible");

            cy.contains("DETECTED").should("be.visible");
        });

        it("displays the correct Capturing Target Pose guide section when sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-target-pose"]').click();

            cy.location("search").should("include", "section=target-pose");

            cy.contains("Capturing Target Pose").should("be.visible");

            cy.contains(
                "Record the pose the patient reaches at the top of the movement"
            ).should("be.visible");

            cy.contains('Click on "Target Pose" to begin the snapshot')
                .should("be.visible");

            cy.contains(
                'Click on "Capture Now" or a timer option to capture the target pose'
            ).should("be.visible");

            cy.contains(
                'Click "Save Exercise" to save mapping or "Redo Target Pose" to recapture'
            ).should("be.visible");

            cy.contains("Skip this step if you didn't select start pose.")
                .should("be.visible");
        });

        it("displays the correct Sensitivity Thresholds guide section when sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-sensitivity-thresholds"]').click();

            cy.location("search").should("include", "section=sensitivity-thresholds");

            cy.contains("Tweaking Sensitivity Thresholds").should("be.visible");

            cy.contains(
                "Adjust how precisely a patient must match the pose to trigger the key press in the Add/Edit Exercise Page."
            ).should("be.visible");

            cy.contains("Drag the Joint Angle Tolerance Slider")
                .should("be.visible");

            cy.contains("Drag the Match Ratio Slider")
                .should("be.visible");

            cy.contains("Drag the Hold Duration Slider")
                .should("be.visible");

            cy.contains(
                'Review thresholds and click on "Save Edits" to apply changes.'
            ).should("be.visible");

            cy.contains(
                "Clinician should keep in mind the specific patient's ability when adjusting thresholds."
            ).should("be.visible");
        });

        it("displays the correct Edit Saved Exercise guide section when sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-edit-saved-exercise"]').click();

            cy.location("search").should("include", "section=edit-saved-exercise");

            cy.contains("Edit Saved Exercise Mapping").should("be.visible");

            cy.contains(
                "Adjust how precisely a patient must match the pose to trigger the key press in the Add/Edit Exercise Page."
            ).should("be.visible");

            cy.contains('Click on "Edit" to update the specific exercise mapping')
                .should("be.visible");

            cy.contains("Update the fields as required")
                .should("be.visible");

            cy.contains(
                'Click "Redo Calibration" to start over or "Save Edits" to update mapping'
            ).should("be.visible");

            cy.contains(
                "This is available in the Patient's Settings page OR in the Launch Session page."
            ).should("be.visible");
        });

        it("displays the correct Delete Saved Exercise guide section when sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-delete-saved-exercise"]').click();

            cy.location("search").should("include", "section=delete-saved-exercise");

            cy.contains("Delete Saved Exercise").should("be.visible");

            cy.contains(
                "Remove a patient's calibrated exercise mapping from the Patient's Settings Page."
            ).should("be.visible");

            cy.contains('Click on "Delete" to remove the specific exercise mapping')
                .should("be.visible");

            cy.contains('Select "Delete Exercise" to delete the selected mapping')
                .should("be.visible");

            cy.contains(
                "This cannot be undone. The patient's calibrated exercise mapping will be removed from the records and cannot be recovered."
            ).should("be.visible");
        });
    });

    describe("Launch Session", () => {
        it("displays the correct Getting Ready For Session guide section when sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-getting-ready"]').click();

            cy.location("search").should("include", "section=getting-ready");

            cy.contains("Getting Ready For Session").should("be.visible");

            cy.contains(
                "Choose which exercise mappings are active for this session and check live webcam"
            ).should("be.visible");

            cy.contains('Click on "Launch Session" to go to a Patient\'s Session page')
                .should("be.visible");

            cy.contains("Review the list of previously mapped movements.")
                .should("be.visible");

            cy.contains(
                "Toggle on the specific mappings you want to use for this rehabilitation session"
            ).should("be.visible");

            cy.contains(
                "Check the live camera preview is working and the patient is DETECTED"
            ).should("be.visible");
        });

        it("displays the correct Starting and Stopping Session guide section when sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-start-and-stop"]').click();

            cy.location("search").should("include", "section=start-and-stop");

            cy.contains("Starting and Stopping Session").should("be.visible");

            cy.contains(
                "Begin the live session and end it when the patient is finished."
            ).should("be.visible");

            cy.contains(
                'Click "Start Session" to start the patient\'s rehabilitation'
            ).should("be.visible");

            cy.contains("Confirm Session is Active")
                .should("be.visible");

            cy.contains("Now you can begin the rehabilitation session")
                .should("be.visible");

            cy.contains('Click "Stop Session" to end')
                .should("be.visible");
        });


        it("displays the correct Useful In-game Features guide section when sidebar button is clicked", () => {
            cy.get('[data-testid="guideNavButton-in-game-features"]').click();

            cy.location("search").should("include", "section=in-game-features");

            cy.contains("Useful In-game Features").should("be.visible");

            cy.contains(
                "A few extra controls that make it easier to run and monitor a live session."
            ).should("be.visible");

            cy.contains(
                "Click on the Full Screen icon to maximise the app's screen"
            ).should("be.visible");

            cy.contains(
                'Click on "End Session" to see the Exercise Logging Report'
            ).should("be.visible");

            cy.contains(
                "Click on Pin to make the app's window stay on top"
            ).should("be.visible");
        });
    });
});
