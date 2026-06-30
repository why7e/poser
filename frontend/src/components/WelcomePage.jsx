import { useNavigate } from "react-router-dom";
import styles from '../styles/WelcomePage.module.css';
import logo from "../assets/logo.png";
import heroImg from "../assets/hero-img.png";

function WelcomePage() {
  const navigate = useNavigate();

  return (
    <div className={styles.welcome}>
        <div className={styles.header}>
          <div className={styles.headerLeft}>
            <img className={styles.headerImg} src={logo} alt="logo"/>
            <p className={styles.logoName}>
              Human Controller
            </p>
          </div>
        </div>

        <div className={styles.heroSection}>
          <h1 className={styles.heading}>Clinical Motion Mapping</h1>
          <p className={styles.subheading}>Transform Rehabilitation Through Gaming</p>
          <div className={styles.heroButtons}>
            <button className={styles.primaryBtn} onClick={() => navigate("/calibration")}>
              Start Calibration →
            </button>

            <button className={styles.secondaryBtn} onClick={() => navigate("/session")}>
              Launch Session
            </button>
          </div>
          <img className={styles.heroImg} src={heroImg} alt="Skeleton tracking of human body"/>
        </div>

        <div className={styles.footer}>
          <div className={styles.footerLeft}>
            <p className={styles.footerLogoName}>
              &copy; 2026 Human Controller
            </p>
          </div>
        </div>
    </div>
  );
}

export default WelcomePage;