import MoreActionsMenu from "./MoreActionsMenu.jsx";
import defaultProfileIcn from "../../public/default-profile-icon.png";
import styles from "../../styles/DashboardPage.module.css";
import { formatPatientName } from "../../utils/patientName.js";

/**
 * PatientCard: displays a patient in the dashboard's grid view.
 *  - renders one patient as a grid card
 *
 * @param {Object} props
 * @param {Object} props.patient
 * @param {Object} props.actions
 * @param {Function} props.onOpen
 */
function PatientCard({ patient, actions, onOpen }) {
  return (
    <div
      data-testid={`patientCard-${patient.mrn}`}
      className={styles.card}
      onClick={onOpen}
    >
      {/* patient's photo or default profile icon if no photo was uploaded */}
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

      {/* patient's full name and more actions button */}
      <div className={styles.cardNameRow}>
        <p
          data-testid={`patientNameGrid-${patient.mrn}`}
          className={styles.cardName}
          title={`${patient.firstName} ${patient.lastName}`}
        >
          {formatPatientName(patient.firstName, patient.lastName)}
        </p>
        <MoreActionsMenu {...actions} />
      </div>

      {/* patient's type of rehabilitation */}
      <p
        data-testid={`patientTypeGrid-${patient.mrn}`}
        className={styles.patientType}
      >
        {patient.type}
      </p>
    </div>
  );
}

export default PatientCard;
