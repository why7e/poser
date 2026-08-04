import styles from "../../styles/Step.module.css";

// format the items in each step
function Step({ number, title, description, children }) {
  return (
    <div className={styles.step}>
      <div className={styles.stepHeader}>
        <span className={styles.stepNumber}>
          {number}
        </span>
        <div className={styles.stepSection}>
          <h3 className={styles.stepTitle}>
            {title}
          </h3>
          {description && 
            <p className={styles.stepDescription}>
              {description}
            </p>}
        </div>
      </div>
      {children && <div className={styles.stepVisual}>{children}</div>}
    </div>
  );
}

export default Step;