import { Link, useNavigate } from "react-router";
import styles from "../styles/Header.module.css";
import logo from "../public/logo.png";
import userGuideIcn from "../public/user-guide-icon.png";

/**
 * Header: shared navigation bar at top of window and is rendered on every page
 * @param {"default"|"white"|"blue"} variant - background colour of the header
 * @param {ReactNode} children - optional page-specific content shown in the 
 *   center of the header (e.g. patient's name)
 * Renders the app logo and title (links to welcome) and a button linking to the
 * user guide.
 */
function Header({ variant = "default", children }) {
  const navigate = useNavigate();

  // background colour styles
  const variantClass =
    variant === "white"
      ? styles.white
      : variant === "blue"
        ? styles.blue
        : styles.default;

  return (
    <div className={`${styles.header} ${variantClass}`}>
      {/* Logo + app name links to welcome page */}
      <Link
        to="/"
        className={styles.headerLeft}
        aria-label="Human Controller home"
      >
        <img className={styles.headerImg} src={logo} alt="" />
        <p className={styles.logoName}>Human Controller</p>
      </Link>

      <div className={styles.headerContent}>
        {children}
      </div>
      
      {/* Link to user guide page */}
      <div className={styles.headerRight}>
        <button
          data-testid="userGuideIconButton"
          className={styles.userGuideBtn}
          onClick={() => navigate("/guide")}
        >
          <img 
            className={styles.userGuideIcn}
            src={userGuideIcn}
            alt="go to user guide"
          />
        </button>
      </div>
    </div>
  );
}

export default Header;
