import { useEffect, useState } from 'react';
import { guideNav } from '../../data/guideContent';
import styles from '../../styles/Sidebar.module.css';

function Sidebar() {
  const [activeId, setActiveId] = useState(guideNav[0].items[0].id);

  useEffect(() => {
    const observer = new IntersectionObserver(
      (entries) => {
        entries.forEach((entry) => {
          if (entry.isIntersecting) setActiveId(entry.target.id);
        });
      },
      // { rootMargin: "-20% 0px -70% 0px" }
    );
    guideNav.forEach((group) =>
      group.items.forEach((item) => {
        const el = document.getElementById(item.id);
        if (el) observer.observe(el);
      })
    );
    return () => observer.disconnect();
  }, []);

  return (
    <nav className={styles.sideMenu}>
      {guideNav.map((group) => (
        <div className={styles.menuList} key={group.section}>
          <p className={styles.sectionLabel}>{group.section}</p>
          {group.items.map((item) => (
            <a
              key={item.id}
              href={`#${item.id}`}
              className={`${styles.navItem} ${item.indent ? styles.indent : ""} ${
                activeId === item.id ? styles.active : ""
              }`}
            >
              {item.label}
            </a>
          ))}
        </div>
      ))}
    </nav>
  );
}

export default Sidebar;