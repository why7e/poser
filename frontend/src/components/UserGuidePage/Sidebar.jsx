import { Link } from 'react-router';
import { guideNav } from '../../data/guideContent';
import styles from '../../styles/Sidebar.module.css';

function Sidebar({ activeId, onSelect }) {
  return (
    <nav data-testid="userGuideSideBar" className={styles.sideMenu}>
      {guideNav.map((group) => (
        <div className={styles.menuList} key={group.section}>
          <p className={styles.sectionLabel}>{group.section}</p>
          {group.items.map((item) => (
            <button
              data-testid={`guideNavButton-${item.id}`}
              key={item.id}
              onClick={() => onSelect(item.id)}
              className={`${styles.navItem} ${item.indent ? styles.indent : ''} ${
                activeId === item.id ? styles.active : ''
              }`}
            >
              {item.label}
            </button>
          ))}
        </div>
      ))}
    </nav>
  );
}

export default Sidebar;