import { Link } from "react-router-dom";
import styles from "../styles/Header.module.css";
import logo from "../assets/logo.png";

function Header({ variant = "default", children }) {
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

      <div className={styles.headerContent}>{children}</div>
    </div>
  );
}

export default Header;
