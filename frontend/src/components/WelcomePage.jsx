import { Link } from "react-router-dom";
import Header from "./Header.jsx";
import styles from "../styles/WelcomePage.module.css";
import heroImg from "../assets/hero-img.png";

function WelcomePage() {
  return (
    <div className={styles.welcome}>
      <Header variant="white" />
      <div className={styles.heroSection}>
        <h1 className={styles.heading}>Clinical Motion Mapping</h1>
        <p className={styles.subheading}>
          Transform Rehabilitation Through Gaming
        </p>
        <div className={styles.heroButtons}>
          {/* central dashboard to manage all patients */}
          <Link to="/dashboard" className={styles.primaryBtn}>
            Go to Dashboard
          </Link>
          
          <Link to="/addExercise" className={styles.primaryBtn}>
            Add New Exercise →
          </Link>

          <Link to="/session" className={styles.secondaryBtn}>
            Launch Session
          </Link>
          {/* walkthrough guide */}
        </div>
        <img
          className={styles.heroImg}
          src={heroImg}
          alt="Skeleton tracking of human body"
        />
      </div>

      <div className={styles.footer}>
        <div className={styles.footerLeft}>
          <p className={styles.footerLogoName}>&copy; 2026 Human Controller</p>
        </div>
      </div>
    </div>
  );
}

export default WelcomePage;
