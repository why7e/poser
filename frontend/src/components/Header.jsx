import { Link, useNavigate } from "react-router";
import styles from "../styles/Header.module.css";
import logo from "../assets/logo.png";
import userGuideIcn from "../assets/user-guide-icon.png";

function Header({ variant = "default", children }) {
  const navigate = useNavigate();

  const variantClass =
    variant === "white"
      ? styles.white
      : variant === "blue"
        ? styles.blue
        : styles.default;

  return (
    <div className={`${styles.header} ${variantClass}`}>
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
          onClick={() => navigate('/guide')}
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
