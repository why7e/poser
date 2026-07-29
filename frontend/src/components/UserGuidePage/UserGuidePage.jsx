import React from 'react';
import { useNavigate } from 'react-router-dom';
import Header from '../Header';
import styles from '../../styles/UserGuidePage.module.css';
import leftArrowIcn from '../../assets/left-arrow.png';
import rightArrowIcn from '../../assets/right-arrow.png';
import Sidebar from './Sidebar';
import AddPatientRecord from './Sections/AddPatientRecord';

function UserGuidePage() {
  const navigate = useNavigate();
  return (
    <div className={styles.userGuidePage}>
      <Header />
      <div className={styles.topContent}>
        {/* Navigates back to welcome page */}
        <button className={styles.navBtn} onClick={() => navigate('/')}>
          <img className={styles.arrowIcn} src={leftArrowIcn} alt="" />
          Back to Home
        </button>
        {/* Navigates back to dashboard page so clincian can start rehab sessions */}
        <button className={styles.navBtn} onClick={() => navigate('/dashboard')}>
          Go to Dashboard
          <img className={styles.arrowIcn} src={rightArrowIcn} alt="" />
        </button>
      </div>
      <div className={styles.main}>
        <Sidebar />
        <div className={styles.contentArea}>
          {/* each of the sections are shown here */}
          <AddPatientRecord />
        </div>
      </div>
    </div>
  )
}

export default UserGuidePage