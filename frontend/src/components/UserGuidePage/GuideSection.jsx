import styles from "../../styles/GuideSection.module.css";

function GuideSection({ id, title, description, children, onNext, nextLabel }) {
  return (
    <section id={id} className={styles.section}>
      <h2 className={styles.title}>{title}</h2>
      <p className={styles.description}>{description}</p>
      <hr className={styles.divider} />
      {children}
      {onNext && (
        <>
          <button type="button" className={styles.nextLink} onClick={onNext}>
            Next: {nextLabel}
          </button>
        </>
      )}
    </section>
  );
}

export default GuideSection;