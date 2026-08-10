import styles from "../../styles/Step.module.css";

/**
 * Step: a single numbered step within a guide section, with an optional
 * description and visual content (screenshots to explain the step in a section)
 * @param {number|string} number - step number displayed in the badge
 * @param {string} title - step title
 * @param {string} description - optional supporting text shown under the title
 *    to help explain the step in more detail 
 * @param {ReactNode} children - visual content rendered below the step
 */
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
