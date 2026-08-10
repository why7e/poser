import { useState, useRef, useEffect } from "react";
import styles from "../../styles/MoreActionsMenu.module.css";
import moreActionsIcn from "../../public/more-actions-icon.png";
import launchIcn from "../../public/launch-icon.png";
import deleteIcn from "../../public/delete-icon.png";
import editDetailsIcn from "../../public/edit-details-icon.png";

const MENU_WIDTH_ESTIMATE = 210;

/**
 * MoreActionsMenu: ⋮ dropdown menu used on patient cards/rows, offers
 * launch session, edit, and delete actions. Closes on outside click and
 * flips its alignment to stay within the viewport near screen edges
 * @param {Function} onLaunchSession - called when "Launch Session" is chosen
 * @param {Function} onEdit - called when "Edit Patient Details" is chosen
 * @param {Function} onDelete - called when "Delete Patient" is chosen
 */
function MoreActionsMenu({ onLaunchSession, onEdit, onDelete }) {
  const [isOpen, setIsOpen] = useState(false);
  const [alignRight, setAlignRight] = useState(false);
  const wrapperRef = useRef(null);

  // Closes the menu when the user clicks anywhere outside of it.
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

  /**
   * Function that opens/closes the menu
   *  Before opening, measures the remaining space to the right of the button
   *  so the menu can flip to align right near the edge of the screen instead of 
   *  overflowing off-screen
   */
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

  /**
   * Function that closes the menu and runs the selected action's callback.
   * @param {Function} callback - the action handler to invoke
   *   (onLaunchSession, onEdit, or onDelete).
   */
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
        // more action menu consists of three buttons for clincian to use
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
