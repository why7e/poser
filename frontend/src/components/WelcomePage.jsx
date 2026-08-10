import { Link } from "react-router";
import Header from "./Header.jsx";
import styles from "../styles/WelcomePage.module.css";
import heroImg from "../public/hero-img.png";

/**
 * WelcomePage: landing page shown at the root route ("/")
 * Introduces the rehabilitation product and directs to the clinicial patient 
 * dashboard and walkthrough user guide
 * Takes no parameters
 */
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
          <Link
            to="/dashboard"
            data-testid="goToDashboardButtonFromWelcomePage"
            className={styles.primaryBtn}
          >
            Go to Dashboard
          </Link>
          {/* walkthrough user guide */}
          <Link to="/guide" data-testid="goToUserGuideButtonFromWelcomePage" className={styles.secondaryBtn}>
            User Guide
          </Link>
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
