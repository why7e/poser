import styles from "../../styles/GuideSection.module.css";

/**
 * GuideSection: a reusable titled section within the user guide page
 * @param {string} id - anchor id used for sidebar navigation/scrolling
 * @param {string} title - section heading
 * @param {string} description - short summary shown under the heading
 * @param {ReactNode} children - the section's main content which is the Step components
 * @param {Function} onNext - optional callback to navigate to the next section;
 *   when omitted, no "Next" button is rendered
 * @param {string} nextLabel - label of the next section, shown in the button text
 */
function GuideSection({ id, title, description, children, onNext, nextLabel }) {
  return (
    <section id={id} className={styles.section}>
      <h2 className={styles.title}>{title}</h2>
      <p className={styles.description}>{description}</p>
      <hr className={styles.divider} />
      {children}
      {onNext && (
        <button type="button" className={styles.nextLink} onClick={onNext}>
          Next: {nextLabel}
        </button>
      )}
    </section>
  );
}

export default GuideSection;
