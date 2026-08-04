import { useState, useRef, useEffect } from "react";
import styles from "../../styles/MoreActionsMenu.module.css";
import moreActionsIcn from "../../assets/more-actions-icon.png";
import launchIcn from "../../assets/launch-icon.png";
import deleteIcn from "../../assets/delete-icon.png";
import editDetailsIcn from "../../assets/edit-details-icon.png";

const MENU_WIDTH_ESTIMATE = 210;

function MoreActionsMenu({ onLaunchSession, onEdit, onDelete }) {
  const [isOpen, setIsOpen] = useState(false);
  const [alignRight, setAlignRight] = useState(false);
  const wrapperRef = useRef(null);

  useEffect(() => {
    if (!isOpen) return;
    const handleClickOutside = (e) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, [isOpen]);

  const handleToggle = (e) => {
    e.stopPropagation();
    if (!isOpen && wrapperRef.current) {
      // measure available space to the right before opening
      const rect = wrapperRef.current.getBoundingClientRect();
      const spaceOnRight = window.innerWidth - rect.right;
      setAlignRight(spaceOnRight < MENU_WIDTH_ESTIMATE);
    }
    setIsOpen((prev) => !prev);
  };

  const handleAction = (callback) => {
    setIsOpen(false);
    callback();
  };

  return (
    <div className={styles.moreActionsWrapper} ref={wrapperRef}>
      <button
        data-testid="patientMoreActionsButton"
        type="button"
        className={styles.moreActionsBtn}
        data-tooltip="More actions"
        onClick={handleToggle}
      >
        <img src={moreActionsIcn} alt="" className={styles.moreActionsIcon} />
      </button>

      {isOpen && (
        <div
          className={`${styles.actionsMenu} ${alignRight ? styles.alignRight : styles.alignLeft}`}
          onClick={(e) => e.stopPropagation()}
        >
          <button
            type="button"
            className={`${styles.actionsMenuItem} ${styles.actionsMenuItemLaunch}`}
            onClick={() => handleAction(onLaunchSession)}
          >
            <img className={styles.actionIcn} src={launchIcn} alt="" />
            Launch Session
          </button>
          <button
            data-testid="editPatientDetailsMenuButton"
            type="button"
            className={`${styles.actionsMenuItem} ${styles.actionsMenuItemEdit}`}
            onClick={() => handleAction(onEdit)}
          >
            <img className={styles.actionIcn} src={editDetailsIcn} alt="" />
            Edit Patient Details
          </button>
          <button
            data-testid="deletePatientMenuButton"
            type="button"
            className={`${styles.actionsMenuItem} ${styles.actionsMenuItemDelete}`}
            onClick={() => handleAction(onDelete)}
          >
            <img className={styles.actionIcn} src={deleteIcn} alt="" />
            Delete Patient
          </button>
        </div>
      )}
    </div>
  );
}

export default MoreActionsMenu;
