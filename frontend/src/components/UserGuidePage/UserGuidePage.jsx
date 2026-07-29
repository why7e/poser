import React from 'react';
import Header from '../Header';
import styles from '../../styles/UserGuidePage.module.css';
import leftArrowIcn from '../../assets/left-arrow.png';
import rightArrowIcn from '../../assets/right-arrow.png';
import Sidebar from './Sidebar';

function UserGuidePage() {
  return (
    <div>
      <Header />
      <div className={styles.topContent}>
        <button className={styles.navBtn}>
          <img className={styles.arrowIcn} src={leftArrowIcn} alt="" />
          Back to Home
        </button>
        <button className={styles.navBtn}>
          Go to Dashboard
          <img className={styles.arrowIcn} src={rightArrowIcn} alt="" />
        </button>
      </div>
      <div className={styles.main}>
        <Sidebar />
        <div className={styles.contentArea}>
          {/* each of the sections are shown here */}
        </div>
      </div>
    </div>
  )
}

export default UserGuidePage