import { useState, useRef, useEffect } from 'react';
import styles from './MoreActionsMenu.module.css';
import moreActionsIcn from '../../../assets/more-actions-icon.png';

function MoreActionsMenu({ onLaunchSession, onEdit, onDelete }) {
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
    </div>
  )
}

export default MoreActionsMenu