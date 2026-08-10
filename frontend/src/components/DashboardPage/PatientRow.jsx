import MoreActionsMenu from "./MoreActionsMenu.jsx";
import styles from "../../styles/DashboardPage.module.css";
import {
  formatPatientFirstName,
  formatPatientLastName,
} from "../../utils/patientName.js";

/**
 * PatientRow: displays a patient in the dashboard's list view.
 *  - renders one patient as a table row
 *
 * @param {Object} props
 * @param {Object} props.patient
 * @param {Object} props.actions
 * @param {Function} props.onOpen
 */
function PatientRow({ patient, actions, onOpen }) {
  return (
    // Show all patient's personal details in one row of the table view
    // including first and last name, DOB, MRN, rehabilitation type, gender
    // and a more actions button
    <tr
      data-testid={`patientList-${patient.mrn}`}
      className={styles.listRow}
      onClick={onOpen}
    >
      <td
        data-testid={`patientFirstNameList-${patient.mrn}`}
        className={styles.listCell}
        title={patient.firstName}
      >
        {formatPatientFirstName(patient.firstName, patient.lastName)}
      </td>

      <td
        data-testid={`patientLastNameList-${patient.mrn}`}
        className={styles.listCell}
        title={patient.lastName}
      >
        {formatPatientLastName(patient.firstName, patient.lastName)}
      </td>

      <td
        data-testid={`patientBirthdateList-${patient.mrn}`}
        className={styles.listCell}
      >
        {patient.birthDate}
      </td>

      <td
        data-testid={`patientMRNList-${patient.mrn}`}
        className={styles.listCell}
      >
        {patient.mrn}
      </td>

      <td
        data-testid={`patientTypeList-${patient.mrn}`}
        className={styles.listCell}
      >
        {patient.type}
      </td>

      <td
        data-testid={`patientGenderList-${patient.mrn}`}
        className={styles.listCell}
      >
        {patient.gender}
      </td>

      <td
        className={styles.listCellActions}
        onClick={(e) => e.stopPropagation()}
      >
        <MoreActionsMenu {...actions} />
      </td>
    </tr>
  );
}

export default PatientRow;
