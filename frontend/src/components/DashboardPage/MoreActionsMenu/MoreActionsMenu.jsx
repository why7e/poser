import { useState, useRef, useEffect } from 'react';
import styles from './MoreActionsMenu.module.css';
import moreActionsIcn from '../../../assets/more-actions-icon.png';
import launchIcn from '../../../assets/launch-icon.png';
import deleteIcn from '../../../assets/delete-icon.png';
import editDetailsIcn from '../../../assets/edit-details-icon.png';


function MoreActionsMenu({ onLaunchSession, onEdit, onDelete }) {
  const [isOpen, setIsOpen] = useState(false);
  const wrapperRef = useRef(null);

  useEffect(() => {
    if (!isOpen) return;
    // if user clicks outside of menu, menu closes 
    const handleClickOutside = (e) => {
      if (wrapperRef.current && !wrapperRef.current.contains(e.target)) {
        setIsOpen(false);
      }
    };

    document.addEventListener('mousedown', handleClickOutside);
    return () => document.removeEventListener('mousedown', handleClickOutside);
  }, [isOpen]);

  const handleAction = (callback) => {
    setIsOpen(false);
    callback();
  };

  return (
    <div className={styles.moreActionsWrapper} ref={wrapperRef}>
      <button
        type="button"
        className={styles.moreActionsBtn}
        data-tooltip="More actions"
        onClick={(e) => {
          e.stopPropagation();
          setIsOpen((prev) => !prev);
        }}
      >
        <img src={moreActionsIcn} alt="" className={styles.moreActionsIcon} />
      </button>

      {isOpen && (
        <div className={styles.actionsMenu} onClick={(e) => e.stopPropagation()}>
          <button
            type="button"
            className={`${styles.actionsMenuItem} ${styles.actionsMenuItemLaunch}`}
            onClick={() => handleAction(onLaunchSession)}
          >
            <img 
              className={styles.actionIcn}
              src={launchIcn}
              alt=""
            />
            Launch Session
          </button>
          <button
            type="button"
            className={`${styles.actionsMenuItem} ${styles.actionsMenuItemEdit}`}
            onClick={() => handleAction(onEdit)}
          >
            <img 
              className={styles.actionIcn}
              src={editDetailsIcn}
              alt=""
            />
            Edit Patient Details
          </button>
          <button
            type="button"
            className={`${styles.actionsMenuItem} ${styles.actionsMenuItemDelete}`}
            onClick={() => handleAction(onDelete)}
          >
            <img 
              className={styles.actionIcn}
              src={deleteIcn}
              alt=""
            />
            Delete Patient
          </button>
        </div>
      )}
    </div>
  );
}

export default MoreActionsMenu;