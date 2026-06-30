import { Link } from "react-router-dom";
import styles from "../styles/Header.module.css";
import logo from "../assets/logo.png";

function Header({ variant = "default", children }) {

  return (
    <div
      className={`${styles.header} ${
        variant === "white" ? styles.white : styles.default
      }`}
    >
      <Link to="/" className={styles.headerLeft}>
        <img className={styles.headerImg} src={logo} alt="logo" />
        <p className={styles.logoName}>Human Controller</p>
      </Link>

      <div className={styles.headerContent}>{children}</div>
    </div>
  );
}

export default Header;
