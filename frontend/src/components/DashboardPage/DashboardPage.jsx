import { BACKEND_PORT } from "../../constants.jsx";
import { useState, useEffect } from "react";
import { useNavigate } from "react-router";
import Header from "../Header.jsx";
import PatientCard from "./PatientCard.jsx";
import PatientRow from "./PatientRow.jsx";
import AddPatientModal from "./PatientModals/AddPatientModal.jsx";
import EditPatientModal from "./PatientModals/EditPatientModal.jsx";
import ConfirmDeleteModal from "../../shared/ConfirmDeleteModal.jsx";
import styles from "../../styles/DashboardPage.module.css";
import listViewIcn from "../../public/list-view.png";
import listViewSelectedIcn from "../../public/list-view-selected.png";
import gridViewIcn from "../../public/grid-view.png";
import gridViewSelectedIcn from "../../public/grid-view-selected.png";
import backBtn from "../../public/back-icon.png";
import searchIcn from "../../public/search-icon.png";
import addPersonIcn from "../../public/add-person-icon.png";

/**
 * Function extracts a user-facing error message from a failed fetch response,
 * preferring the backend's `detail` field when present
 * @param {Response} response - the failed fetch Response
 * @param {string} fallbackMessage - message to use if the response body
 *   has no usable `detail` (e.g. empty or non-JSON body)
 * @returns {Promise<Error>} an Error ready to be thrown
 */
const responseError = async (response, fallbackMessage) => {
  try {
    const body = await response.json();
    if (typeof body.detail === "string" && body.detail.trim()) {
      return new Error(body.detail);
    }
  } catch {
    // The fallback below covers empty and non-JSON error responses.
  }
  return new Error(fallbackMessage);
};

/**
 * DashboardPage: main patient list screen
 *  - Fetches patients, manages state, search, navigation, and modals..
 */
function DashboardPage() {
  const navigate = useNavigate();
  const [patients, setPatients] = useState([]);
  // two views for patient profile "grid" (default) and "list"
  const [profileView, setProfileView] = useState("grid");
  // patient modals
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  const [selectedPatient, setSelectedPatient] = useState(null);
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);
  // search bar
  const [searchQuery, setSearchQuery] = useState("");

  // USE EFFECTS
  // Retrieve the previously saved patients from backend on page load
  useEffect(() => {
    const loadPatients = async () => {
      try {
        const res = await fetch(`http://localhost:${BACKEND_PORT}/patients`);
        if (!res.ok) throw new Error("Failed to load patients");
        const data = await res.json();
        setPatients(
          data.patients.map((p) => ({
            firstName: p.first_name,
            lastName: p.last_name,
            // date of birth
            birthDate: p.date_of_birth,
            // type of rehabilitation
            type: p.rehabilitation_type,
            // medical record number
            mrn: p.mrn,
            // gender
            gender: p.gender,
            // patient id
            patientId: p.patient_id,
            // profile photo
            photoUrl: p.photo || null,
          })),
        );
      } catch (err) {
        console.error("Failed to load patient list:", err);
      }
    };
    loadPatients();
  }, []);

  // Handling Patients in Patient List
  /**
   * Function creates a new patient on the backend and appends it to local state
   * @param {object} newPatient - patient payload built by AddPatientModal
   * @throws rethrows on failure so AddPatientModal can display the error
   */
  const handleAddPatient = async (newPatient) => {
    try {
      const res = await fetch(`http://localhost:${BACKEND_PORT}/patients`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify(newPatient),
      });
      if (!res.ok) throw await responseError(res, "Failed to add patient");
      const data = await res.json();

      // update patient list with new patient
      setPatients((prev) => [
        ...prev,
        {
          firstName: data.first_name,
          lastName: data.last_name,
          birthDate: data.date_of_birth,
          type: data.rehabilitation_type,
          mrn: data.mrn,
          gender: data.gender,
          patientId: data.patient_id,
          photoUrl: data.photo || null,
        },
      ]);
      setIsAddModalOpen(false);
    } catch (err) {
      console.error("Failed to add patient:", err);
      throw err;
    }
  };

  /**
   * Function updates an existing patient on the backend and syncs the change into
   * local state.
   * @param {string} patientId - id of the patient being updated
   * @param {object} updatedPatient - patient payload built by EditPatientModal
   * @throws rethrows on failure so EditPatientModal can display the error
   */
  const handleEditPatient = async (patientId, updatedPatient) => {
    try {
      const res = await fetch(
        `http://localhost:${BACKEND_PORT}/patients/${encodeURIComponent(patientId)}`,
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(updatedPatient),
        },
      );

      if (!res.ok) {
        throw await responseError(res, "Failed to update patient details");
      }
      const data = await res.json();

      setPatients((prev) =>
        prev.map((p) =>
          p.patientId === patientId
            ? {
              firstName: data.first_name,
              lastName: data.last_name,
              birthDate: data.date_of_birth,
              type: data.rehabilitation_type,
              mrn: data.mrn,
              gender: data.gender,
              patientId: data.patient_id,
              photoUrl: data.photo || null,
            }
            : p,
        ),
      );

      setIsEditModalOpen(false);
      setSelectedPatient(null);
    } catch (err) {
      console.error("Failed to edit patient details:", err);
      throw err;
    }
  };

  /**
   * Deletes a patient on the backend and removes it from local state.
   * @param {string} patientId - id of the patient to delete.
   * @throws rethrows on failure so DeletePatientModal can display the error.
   */
  const handleDeletePatient = async (patientId) => {
    try {
      const res = await fetch(
        `http://localhost:${BACKEND_PORT}/patients/${encodeURIComponent(patientId)}`,
        {
          method: "DELETE",
        },
      );

      if (!res.ok) throw new Error("Failed to delete patient");

      setPatients((prev) => prev.filter((p) => p.patientId !== patientId));
      setIsDeleteModalOpen(false);
      setSelectedPatient(null);
    } catch (err) {
      console.error("Failed to delete patient:", err);
      throw err;
    }
  };

  // Function that filters patient list by their name or medical record number (mrn)
  const filteredPatients = patients.filter((patient) => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return true;
    const fullName = `${patient.firstName} ${patient.lastName}`.toLowerCase();
    return (
      fullName.includes(query) || patient.mrn?.toLowerCase().includes(query)
    );
  });

  // Function that navigates user to patient's settings page using their id
  const openPatient = (patientId) => {
    navigate(`/patient/${encodeURIComponent(patientId)}`);
  };

  // Function that navigates to specific modal or launch session that user clicked
  // on in the more actions menu of a specific patient
  const createPatientActions = (patient) => ({
    onLaunchSession: () =>
      navigate(`/session?patient=${encodeURIComponent(patient.patientId)}`),

    onEdit: () => {
      setSelectedPatient(patient);
      setIsEditModalOpen(true);
    },

    onDelete: () => {
      setSelectedPatient(patient);
      setIsDeleteModalOpen(true);
    },
  });

  return (
    <div className={styles.dashboardPage}>
      <Header>
        {/* Search bar  */}
        <div className={styles.searchBar}>
          <img src={searchIcn} alt="" className={styles.searchIcon} />
          <input
            type="text"
            className={styles.searchInput}
            placeholder="Search patient..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
          />
        </div>
      </Header>

      <div className={styles.dashboardHeader}>
        <h1>Patient List</h1>
        <div className={styles.dashboardViews}>
          <button
            className={`${styles.viewIconBtn} ${
              profileView === "grid" ? styles.active : ""
            }`}
            onClick={() => setProfileView("grid")}
          >
            <img
              className={styles.viewIcon}
              src={profileView === "grid" ? gridViewSelectedIcn : gridViewIcn}
              alt="grid view"
            />
          </button>
          <button
            data-testid="patientViewSwitchToListButton"
            className={`${styles.viewIconBtn} ${
              profileView === "list" ? styles.active : ""
            }`}
            onClick={() => setProfileView("list")}
          >
            <img
              className={styles.viewIcon}
              src={profileView === "list" ? listViewSelectedIcn : listViewIcn}
              alt="list view"
            />
          </button>
        </div>
      </div>

      <div className={styles.dashboardBody}>
        {/* Default view of patient list is grid view */}
        {profileView === "grid" ? (
          <div className={styles.gridView}>
            {filteredPatients.map((patient) => (
              <PatientCard
                key={patient.patientId}
                patient={patient}
                actions={createPatientActions(patient)}
                onOpen={() => openPatient(patient.patientId)}
              />
            ))}

            {/* Onboard new patient card to prompt clinician to add patient to dashboard */}
            <div
              className={styles.addCard}
              onClick={() => setIsAddModalOpen(true)}
            >
              <img
                className={styles.addIconGroup}
                src={addPersonIcn}
                alt="add a new patient"
              />
              <span
                data-testid="onboardNewPatientButtonGridView"
                className={styles.addCardText}
              >
                Onboard New Patient
              </span>
            </div>
          </div>
        ) : (
          <table className={styles.listView}>
            <thead>
              <tr>
                <th className={styles.listTitle}>First Name</th>
                <th className={styles.listTitle}>Last Name</th>
                <th className={styles.listTitle}>D.O.B</th>
                <th className={styles.listTitle}>MRN</th>
                <th className={styles.listTitle}>Rehabilitation Type</th>
                <th className={styles.listTitle}>Gender</th>
                {/* no title needed for more actions icon */}
                <th className={styles.listTitle}></th>
              </tr>
            </thead>
            <tbody>
              {filteredPatients.map((patient) => (
                <PatientRow
                  key={patient.patientId}
                  patient={patient}
                  actions={createPatientActions(patient)}
                  onOpen={() => openPatient(patient.patientId)}
                />
              ))}

              {/* Onboard new patient card to prompt clinician to add patient to dashboard */}
              <tr
                data-testid="onboardNewPatientButtonListView"
                className={styles.addRow}
                onClick={() => setIsAddModalOpen(true)}
              >
                <td className={styles.listCell} colSpan={7}>
                  + Onboard New Patient
                </td>
              </tr>
            </tbody>
          </table>
        )}
      </div>

      <div className={styles.dashboardFooter}>
        <img
          className={styles.backBtn}
          src={backBtn}
          alt="go back to previous page"
          onClick={() => navigate(-1)}
        />
      </div>

      {/* Add Patient Modal */}
      {isAddModalOpen && (
        <AddPatientModal
          onClose={() => setIsAddModalOpen(false)}
          onAdd={handleAddPatient}
        />
      )}

      {/* Edit Patient Details Modal */}
      {isEditModalOpen && selectedPatient && (
        <EditPatientModal
          patient={selectedPatient}
          onClose={() => {
            setIsEditModalOpen(false);
            setSelectedPatient(null);
          }}
          onEdit={handleEditPatient}
        />
      )}

      {/* Delete Patient Modal */}
      {isDeleteModalOpen && selectedPatient && (
        <ConfirmDeleteModal
          title="Delete Patient"
          itemName={`${selectedPatient.firstName} ${selectedPatient.lastName}`}
          warningText={`By deleting this patient's profile you won't be able to recover 
            their details or exercise mappings.`}
          confirmLabel="Delete Patient"
          deletingLabel="...Deleting"
          onClose={() => {
            setIsDeleteModalOpen(false);
            setSelectedPatient(null);
          }}
          onDelete={() => handleDeletePatient(selectedPatient.patientId)}
        />
      )}
    </div>
  );
}

export default DashboardPage;
