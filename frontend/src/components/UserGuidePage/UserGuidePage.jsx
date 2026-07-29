import { useEffect } from 'react';
import { useNavigate, useSearchParams } from 'react-router-dom';
import Header from '../Header';
import styles from '../../styles/UserGuidePage.module.css';
import leftArrowIcn from '../../assets/left-arrow.png';
import rightArrowIcn from '../../assets/right-arrow.png';
import Sidebar from './Sidebar';
import { guideSection } from '../../data/guideSection.js';

function UserGuidePage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeId = searchParams.get('section') || 'add-patient-record';
  const ActiveSection = guideSection[activeId];

  useEffect(() => {
    window.scrollTo(0, 0);
  }, [activeId]);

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
        <Sidebar
          activeId={activeId}
          onSelect={(id) => setSearchParams({ section: id })}
        />
        <div className={styles.contentArea}>
          {ActiveSection ? (
            <ActiveSection onNavigate={(id) => setSearchParams({ section: id })} />
          ) : (
            <p>Section not found.</p>
          )}
        </div>
      </div>
    </div>
  )
}

export default UserGuidePage