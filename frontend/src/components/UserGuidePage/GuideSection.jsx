import styles from "../../styles/GuideSection.module.css";

function GuideSection({ id, title, description, children, next }) {
  return (
    // each section has a title, subtitle, divier and footer that displays the next topic
    <section id={id} className={styles.section}>
      <h2 className={styles.title}>{title}</h2>
      <p className={styles.description}>{description}</p>
      <hr className={styles.divider} />
      {children}
      {next && (
        <>
          <hr className={styles.divider} />
          <a href={`#${next.id}`} className={styles.nextLink}>
            Next: {next.label}
          </a>
        </>
      )}
    </section>
  );
}

export default GuideSection;