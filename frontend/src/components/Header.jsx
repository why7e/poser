import { useNavigate } from "react-router-dom";
import styles from "../styles/Header.module.css";
import logo from "../assets/logo.png";

function Header({ variant = "default", children }) {
  const navigate = useNavigate();

  return (
    <div
      className={`${styles.header} ${
        variant === "white" ? styles.white : styles.default
      }`}
    >
      <button className={styles.headerLeft} onClick={() => navigate("/")}>
        <img className={styles.headerImg} src={logo} alt="logo" />
        <p className={styles.logoName}>Human Controller</p>
      </button>

      <div className={styles.headerContent}>{children}</div>
    </div>
  );
}

export default Header;
