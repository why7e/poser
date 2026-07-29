import styles from "../../styles/GuideSection.module.css";
import { Link } from "react-router-dom";

function GuideSection({ id, title, description, children, onNext, nextLabel }) {
  return (
    <section className={styles.section}>
      <h2 className={styles.title}>{title}</h2>
      <p className={styles.description}>{description}</p>
      <hr className={styles.divider} />
      {children}
      {onNext && (
        <>
          <hr className={styles.divider} />
          <button type="button" className={styles.nextLink} onClick={onNext}>
            Next: {nextLabel}
          </button>
        </>
      )}
    </section>
  );
}

export default GuideSection;