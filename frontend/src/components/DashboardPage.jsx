import { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { BACKEND_PORT } from "../constants.jsx";
import Header from './Header';
import styles from '../styles/DashboardPage.module.css';
import listViewIcn from '../assets/list-view.png';
import listViewSelectedIcn from '../assets/list-view-selected.png';
import gridViewIcn from '../assets/grid-view.png';
import gridViewSelectedIcn from '../assets/grid-view-selected.png';
import backBtn from '../assets/back-icon.png';
import searchIcn from '../assets/search-icon.png';
import addPersonIcn from "../assets/add-person-icon.png";

function DashboardPage() {
  const navigate = useNavigate();
  const [patients, setPatients] = useState([]);

  // two views for patient profile "grid" (default) and "list" 
  const [profileView, setProfileView] = useState("grid");
  const [searchTerm, setSearchTerm] = useState("");
  const [isModalOpen, setIsModalOpen] = useState(false);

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
            // type of rehabilitation 
            type: p.type,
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
  

  return (
    <div>
      <Header/>
      {/* need a search bar in the right side of header */}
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
        {patients.length === 0 ? (
            <div className={styles.emptyState}>No patients yet.</div>
          ) : profileView === "grid" ? (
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

              <div className={styles.addCard} onClick={() => setIsModalOpen(true)}>
                <img className={styles.addIconGroup} src={addPersonIcn} alt="" />
                <span className={styles.addCardText}>Onboard New Patient</span>
              </div>
            </div>
          ) : (
            // otherwise if in list view table like style with two columns
            // name and rehabilitation type with each row being a new patient
            <table className={styles.listView}>
              <thead>
                <tr>
                  <th>Name</th>
                  <th>Rehabilitation Type</th>
                </tr>
              </thead>
              <tbody>
                {patients.map((patient) => (
                  <tr
                    key={patient.name}
                    onClick={() => navigate(`/patient/${encodeURIComponent(patient.name)}`)}
                  >
                    <td>{patient.name}</td>
                    <td>{patient.type}</td>
                  </tr>
                ))}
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

      {isModalOpen && (
        <AddPatientModal
          onClose={() => setIsModalOpen(false)}
          onAdd={handleAddPatient}
        />
      )}
    </div>
  )
}

export default DashboardPage