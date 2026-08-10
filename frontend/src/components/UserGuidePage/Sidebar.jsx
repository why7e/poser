import { guideNav } from "../../data/guideContent";
import styles from "../../styles/Sidebar.module.css";

/**
 * Sidebar: navigation menu for the user guide, grouped into three main sections
 *  (managing patients, calibration wizard, launch session)
 * @param {string} activeId - id of the currently selected guide item which is 
 *   used to highlight it in the menu.
 * @param {Function} onSelect - called with an item's id when it is clicked.
 * Menu structure is driven by `guideNav` (see data/guideContent.js).
 */
function Sidebar({ activeId, onSelect }) {
  return (
    <nav data-testid="userGuideSideBar" className={styles.sideMenu}>
      {guideNav.map((group) => (
        <div className={styles.menuList} key={group.section}>
          <p className={styles.sectionLabel}>{group.section}</p>
          {/* the contents of the sidebar can be clicked on to navigate to the specific section of guide */}
          {group.items.map((item) => (
            <button
              data-testid={`guideNavButton-${item.id}`}
              key={item.id}
              onClick={() => onSelect(item.id)}
              className={`${styles.navItem} ${item.indent ? styles.indent : ""} ${
                activeId === item.id ? styles.active : ""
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
