import { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { BACKEND_PORT } from "../../constants.jsx";
import Header from '../Header.jsx';
import AddPatientModal from "./AddPatientModal/AddPatientModal.jsx";
import styles from '../styles/DashboardPage.module.css';
import listViewIcn from '../assets/list-view.png';
import listViewSelectedIcn from '../assets/list-view-selected.png';
import gridViewIcn from '../assets/grid-view.png';
import gridViewSelectedIcn from '../assets/grid-view-selected.png';
import backBtn from '../assets/back-icon.png';
import searchIcn from '../assets/search-icon.png';
import addPersonIcn from '../assets/add-person-icon.png';
import moreActionsIcn from '../assets/more-actions-icon.png';

function DashboardPage() {
  const navigate = useNavigate();
  const [patients, setPatients] = useState([]);
  // two views for patient profile "grid" (default) and "list" 
  const [profileView, setProfileView] = useState("grid");
  // add patient modal 
  const [isAddModalOpen, setIsAddModalOpen] = useState(false);
  // edit patient modal 
  const [isEditModalOpen, setIsEditModalOpen] = useState(false);
  // delete patient modal 
  const [isDeleteModalOpen, setIsDeleteModalOpen] = useState(false);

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
            name: p.name,
            // date of birth 
            birthDate: p.birthDate,
            // type of rehabilitation 
            type: p.type,
            // medical record number 
            mrn: p.mrn,
            // profile picture
            photoUrl: p.photoUrl || null,
          })),
        );
      } catch (err) {
        console.error("Failed to load pose list:", err);
      }
    };
    loadPatients();
  }, []);

  // Handling Patient Details 
  // Add Patient 
  
  // Delete Patient 

  // Edit Patient

  // Search functionality 

  return (
    <div>
      <Header/>
      {/* TO DO: Search bar in the right side of header */}
      <div className={styles.dashboardHeader}>
        <h1>Patient List</h1>
        <div className={styles.dashboardViews}>
          <button
            className={
              `${styles.viewIconBtn} ${profileView === "grid" 
                ? styles.active : ""}`
            }
            onClick={() => setProfileView("grid")}
          >
            <img
              className={styles.viewIcon}
              src={profileView === "grid" ? gridViewSelectedIcn : gridViewIcn}
              alt="grid view"
            />
          </button>
          <button
            className={
              `${styles.viewIconBtn} ${profileView === "list" 
                ? styles.active : ""}`
            }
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
            {patients.map((patient) => (
              <div
                key={patient.name}
                className={styles.card}
                onClick={() => navigate(`/patient/${encodeURIComponent(patient.name)}`)}
              >
                <div className={styles.avatarFrame}>
                  {patient.photoUrl ? (
                    <img src={patient.photoUrl} alt={patient.name} />
                  ) : (
                    <span>{patient.name.charAt(0)}</span>
                  )}
                </div>
                <p className={styles.patientName}>{patient.name}</p>
                <p className={styles.patientType}>{patient.type}</p>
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
                alt="add patient"
              />
              <span className={styles.addCardText}>
                Onboard New Patient
              </span>
            </div>
          </div>
        ) : (
          <table className={styles.listView}>
            <thead>
              <tr>
                <th className={styles.listTitle}>Name</th>
                <th className={styles.listTitle}>D.O.B</th>
                <th className={styles.listTitle}>MRN</th>
                <th className={styles.listTitle}>Rehabilitation Type</th>
              </tr>
            </thead>
            <tbody>
              {patients.map((patient) => (
                <tr
                  className={styles.listRow}
                  key={patient.name}
                  onClick={() => navigate(`/patient/${encodeURIComponent(patient.name)}`)}
                >
                  <td className={styles.listCell}>{patient.name}</td>
                  <td className={styles.listCell}>{patient.birthDate}</td>
                  <td className={styles.listCell}>{patient.mrn}</td>
                  <td className={styles.listCell}>{patient.type}</td>
                </tr>
              ))}

              {/* Onboard new patient card to prompt clinician to add patient to dashboard */}
              <tr
                className={styles.addRow}
                onClick={() => setIsAddModalOpen(true)}
              >
                <td 
                  className={styles.listCell}
                  colSpan={4}
                >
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
        {/* add info icon */}
      </div>

      {isAddModalOpen && (
        <AddPatientModal
          onClose={() => setIsAddModalOpen(false)}
          onAdd={handleAddPatient}
        />
      )}

      {isEditModalOpen && (
        <EditPatientModal
          onClose={() => setIsEditModalOpen(false)}
          onEdit={handleEditPatient}
        />
      )}

      {isDeleteModalOpen && (
        <DeletePatientModal
          onClose={() => setIsDeleteModalOpen(false)}
          onDelete={handleDeletePatient}
        />
      )}

    </div>
  )
}

export default DashboardPage