import styles from "../../styles/EditExercisePage.module.css";

/**
 * One limb card: a "select all" checkbox plus one checkbox per joint.
 * @param {{
 *  group: object, selectedCount: number, disabled: boolean, isWholeGroupSelected: boolean,
 *  isJointSelected: (id: number) => boolean, onToggleGroup: () => void,
 *  onToggleJoint: (id: number) => void
 * }} props
 */
const LimbCard = ({
  group,
  selectedCount,
  disabled,
  isWholeGroupSelected,
  isJointSelected,
  onToggleGroup,
  onToggleJoint,
}) => (
  <div data-testid={`detectionGroup-${group.id}`} className={styles.limbCard}>
    <div className={styles.limbHeader}>
      <span
        data-testid={`detectionGroupCount-${group.id}`}
        className={styles.limbTitle}
      >
        {selectedCount}/{group.joints.length} {group.label}
      </span>
    </div>

    <div className={styles.limbOptions}>
      <label className={styles.jointOption}>
        <input
          data-testid={`selectAllGroup-${group.id}`}
          type="checkbox"
          checked={isWholeGroupSelected}
          onChange={onToggleGroup}
          disabled={disabled}
        />
        <span>Select All</span>
      </label>

      {group.joints.map((joint) => (
        <label key={joint.id} className={styles.jointOption}>
          <input
            data-testid={`jointCheckbox-${joint.id}`}
            type="checkbox"
            checked={isJointSelected(joint.id)}
            onChange={() => onToggleJoint(joint.id)}
            disabled={disabled}
          />
          <span>{joint.label}</span>
        </label>
      ))}
    </div>
  </div>
);

/**
 * Detection area section: "Full Body" toggle plus the four limb cards.
 * The counting/selection predicates are passed in from the form hook so
 * this component stays purely presentational.
 * @param {{
 *   groups: object[],
 *   selectedJoints: number[]|null,
 *   disabled: boolean,
 *   onFullBodyChange: (checked: boolean) => void,
 *   isJointSelected: (id: number) => boolean,
 *   countSelectedJointsInGroup: (group: object) => number,
 *   isWholeGroupSelected: (group: object) => boolean,
 *   onToggleJoint: (id: number) => void,
 *   onToggleGroup: (group: object) => void,
 * }} props
 */
const DetectionAreaSection = ({
  groups,
  selectedJoints,
  disabled,
  description,
  onFullBodyChange,
  isJointSelected,
  countSelectedJointsInGroup,
  isWholeGroupSelected,
  onToggleJoint,
  onToggleGroup,
}) => (
  <section className={styles.box}>
    <div className={styles.detectionTitleRow}>
      <h2 className={styles.boxTitle}>Detection Area</h2>
      {/* Select all body joints checkbox toggle */}
      <label className={styles.fullBodyOption}>
        <input
          data-testid="fullBodyCheckbox"
          type="checkbox"
          checked={selectedJoints === null}
          onChange={(event) => onFullBodyChange(event.target.checked)}
          disabled={disabled}
        />
        <span>Full Body</span>
      </label>
    </div>
    {description && <p className={styles.description}>{description}</p>}
    {/* Display all available limbs for selection */}
    <div className={styles.detectionGrid}>
      {groups.map((group) => (
        <LimbCard
          key={group.id}
          data-testid={`detectionGroup-${group.id}`}
          group={group}
          selectedCount={countSelectedJointsInGroup(group)}
          disabled={disabled}
          isWholeGroupSelected={isWholeGroupSelected(group)}
          isJointSelected={isJointSelected}
          onToggleGroup={() => onToggleGroup(group)}
          onToggleJoint={onToggleJoint}
        />
      ))}
    </div>
  </section>
);

export default DetectionAreaSection;
