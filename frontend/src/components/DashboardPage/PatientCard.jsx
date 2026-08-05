import MoreActionsMenu from "./MoreActionsMenu.jsx";
import defaultProfileIcn from "../../public/default-profile-icon.png";
import styles from "../../styles/DashboardPage.module.css";
import {
  formatPatientName,
} from "../../utils/patientName.js";

/**
 * PatientCard: displays a patient in the dashboard's grid view.
 *  - renders one patient as a grid card
 * 
 * @param {Object} props
 * @param {Object} props.patient
 * @param {Object} props.actions
 * @param {Function} props.onOpen
 */
function PatientCard({
  patient,
  actions,
  onOpen,
}) {
  return (
    <div
      className={styles.card}
      onClick={onOpen}
    >
      {patient.photoUrl ? (
        <img
          src={patient.photoUrl}
          alt={`${patient.firstName} ${patient.lastName}`}
          className={styles.cardPhoto}
        />
      ) : (
        <img
          src={defaultProfileIcn}
          alt="default profile icon"
          className={styles.cardPhotoPlaceholder}
        />
      )}

      <div className={styles.cardNameRow}>
        <p
          className={styles.cardName}
          title={`${patient.firstName} ${patient.lastName}`}
        >
          {formatPatientName(
            patient.firstName,
            patient.lastName,
          )}
        </p>

        <MoreActionsMenu {...actions} />
      </div>

      <p className={styles.patientType}>
        {patient.type}
      </p>
    </div>
  );
}

export default PatientCard;
