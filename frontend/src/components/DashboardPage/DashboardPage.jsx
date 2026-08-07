import { BACKEND_PORT } from '../../constants.jsx';
import { useState, useEffect, useRef } from 'react';
import { useNavigate } from 'react-router';
import Header from '../Header.jsx';
import AddPatientModal from './PatientModals/AddPatientModal.jsx';
import EditPatientModal from './PatientModals/EditPatientModal.jsx';
import DeletePatientModal from './PatientModals/DeletePatientModal.jsx';
import MoreActionsMenu from './MoreActionsMenu.jsx';
import styles from '../../styles/DashboardPage.module.css';
import {
  formatPatientFirstName,
  formatPatientLastName,
  formatPatientName,
} from '../../utils/patientName.js';

// icons
import listViewIcn from "../../assets/list-view.png";
import listViewSelectedIcn from "../../assets/list-view-selected.png";
import gridViewIcn from "../../assets/grid-view.png";
import gridViewSelectedIcn from "../../assets/grid-view-selected.png";
import backBtn from "../../assets/back-icon.png";
import searchIcn from "../../assets/search-icon.png";
import addPersonIcn from "../../assets/add-person-icon.png";
import defaultProfileIcn from "../../assets/default-profile-icon.png";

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
  // Add Patient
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

  // Edit Patient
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

  // Delete Patient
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

  // Search functionality
  const filteredPatients = patients.filter((patient) => {
    const query = searchQuery.trim().toLowerCase();
    if (!query) return true;
    const fullName = `${patient.firstName} ${patient.lastName}`.toLowerCase();
    return (
      fullName.includes(query) ||
      patient.mrn?.toLowerCase().includes(query)
    );
  });

  return (
    <div className={styles.dashboardPage}>
      <Header>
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
        {profileView === "grid" ? (
          <div className={styles.gridView}>
            {filteredPatients.map((patient) => (
              <div
                data-testid={`patientCard-${patient.mrn}`}
                key={patient.patientId}
                className={styles.card}
                // navigate to patient details page using patient id as it is unique
                onClick={() =>
                  navigate(`/patient/${encodeURIComponent(patient.patientId)}`)
                }
              >
                {/* display patient's profile photo */}
                {patient.photoUrl ? (
                  <img
                    src={patient.photoUrl}
                    alt={`${patient.firstName} ${patient.lastName}`}
                    className={styles.cardPhoto}
                  />
                ) : (
                  <img
                    src={defaultProfileIcn}
                    alt="default profile icon"
                    className={styles.cardPhotoPlaceholder}
                  />
                )}

                {/* show patient's full name */}
                <div className={styles.cardNameRow}>
                  <p
                    data-testid={`patientNameGrid-${patient.mrn}`}
                    className={styles.cardName}
                    title={`${patient.firstName} ${patient.lastName}`}
                  >
                    {formatPatientName(patient.firstName, patient.lastName)}
                  </p>
                  <MoreActionsMenu
                    onLaunchSession={() =>
                      navigate(
                        `/session?patient=${encodeURIComponent(patient.patientId)}`,
                      )
                    }
                    onEdit={() => {
                      setSelectedPatient(patient);
                      setIsEditModalOpen(true);
                    }}
                    onDelete={() => {
                      setSelectedPatient(patient);
                      setIsDeleteModalOpen(true);
                    }}
                  />
                </div>

                {/* show patient's rehabilitation type */}
                <p
                  data-testid={`patientTypeGrid-${patient.mrn}`}
                  className={styles.patientType}
                >
                  {patient.type}
                </p>
              </div>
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
                <tr
                  data-testid={`patientList-${patient.mrn}`}
                  className={styles.listRow}
                  key={patient.patientId}
                  onClick={() =>
                    navigate(
                      `/patient/${encodeURIComponent(patient.patientId)}`,
                    )
                  }
                >
                  <td data-testid={`patientFirstNameList-${patient.mrn}`} className={styles.listCell} title={patient.firstName}>
                    {formatPatientFirstName(
                      patient.firstName,
                      patient.lastName,
                    )}
                  </td>
                  <td data-testid={`patientLastNameList-${patient.mrn}`} className={styles.listCell} title={patient.lastName}>
                    {formatPatientLastName(
                      patient.firstName,
                      patient.lastName,
                    )}
                  </td>
                  <td data-testid={`patientBirthdateList-${patient.mrn}`} className={styles.listCell}>{patient.birthDate}</td>
                  <td data-testid={`patientMRNList-${patient.mrn}`} className={styles.listCell}>{patient.mrn}</td>
                  <td data-testid={`patientTypeList-${patient.mrn}`} className={styles.listCell}>{patient.type}</td>
                  <td data-testid={`patientGenderList-${patient.mrn}`} className={styles.listCell}>{patient.gender}</td>
                  <td
                    className={styles.listCellActions}
                    onClick={(e) => e.stopPropagation()}
                  >
                    <MoreActionsMenu
                      onLaunchSession={() =>
                        navigate(
                          `/session?patient=${encodeURIComponent(patient.patientId)}`,
                        )
                      }
                      onEdit={() => {
                        setSelectedPatient(patient);
                        setIsEditModalOpen(true);
                      }}
                      onDelete={() => {
                        setSelectedPatient(patient);
                        setIsDeleteModalOpen(true);
                      }}
                    />
                  </td>
                </tr>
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
          alt="back to welcome page"
          onClick={() => navigate("/")}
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
        <DeletePatientModal
          patient={selectedPatient}
          onClose={() => {
            setIsDeleteModalOpen(false);
            setSelectedPatient(null);
          }}
          onDelete={handleDeletePatient}
        />
      )}
    </div>
  );
}

export default DashboardPage;
