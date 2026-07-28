import React from 'react';
import Header from './Header';
import styles from "../styles/UserGuidePage.module.css";

function UserGuidePage() {
  return (
    <div>
      <Header />
      <div className={styles.topContent}>
        <button className={styles.navBtn}>
          Back to Home
        </button>
        <button className={styles.navBtn}>
          Go to Dashboard
        </button>
      </div>
      <div className={styles.mainContent}>UserGuidePage</div>
    </div>
  )
}

export default UserGuidePage