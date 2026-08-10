import styles from "../../styles/LaunchSessionPage.module.css";

/**
 * ExerciseSidebar: displays the list of exercises available during a session
 *
 * The sidebar is responsible for presenting exercise information, allowing
 * exercises to be enabled or disabled before a session starts, opening the
 * exercise editor, and starting or ending the current session
 *
 * @param {Object} props
 * @returns {JSX.Element}
 */
function ExerciseSidebar({
  exercises,
  loading,
  error,
  started,
  matchedExercise,
  allExercisesSelected,
  onToggleExercise,
  onToggleAllExercises,
  onEditExercise,
  onCalibration,
  onSessionToggle
}) {
  return (
    <div className={styles.sideBar}>
      <div className={styles.exerciseList}>
        <h2 className={styles.sideBarHeading}>
          Active Exercises
        </h2>
        <div className={styles.exerciseScrollArea}>
          {/* Only meaningful once there's something to select, and locked once a session is running */}
          {!loading && !error && exercises.length > 0 && (
            <label className={styles.selectAllOption}>
              <span>Select All</span>
              <input
                type="checkbox"
                checked={allExercisesSelected}
                onChange={(e) => onToggleAllExercises(e.target.checked)}
                disabled={started}
              />
            </label>
          )}

          <div className={styles.exerciseCards}>

            {loading && (
              <p className={styles.emptyState}>
                Loading exercises...
              </p>
            )}

            {!loading && error && (
              <p className={styles.emptyState}>
                {error}
              </p>
            )}

            {/* Guide the clinician to calibration if no exercises have been created */}
            {!loading &&
              !error &&
              exercises.length === 0 && (
              <p className={styles.emptyState}>
                No saved exercises yet.
                <span
                  className={styles.emptyStateLink}
                  onClick={onCalibration}
                >
                  {" "}Click here
                </span>
              </p>
            )}

            {/* Render each configured exercise and its current state */}
            {exercises.map((exercise) => (
              
              <div
                key={exercise.name}
                // Highlight the exercise currently recognised by pose matching
                className={`${styles.exercise}
                ${matchedExercise === exercise.name && exercise.enabled
                ? styles.exerciseActive
                : ""
              }
                ${started && !exercise.enabled
                ? styles.exerciseInactive
                : ""
              }`}
              >
                <h3>{exercise.name}</h3>

                <p>
                  KEY: {exercise.keystroke ?? "—"}
                </p>

                {/* Exercise mappings cannot be changed while a session is running */}
                <button
                  className={styles.editBtn}
                  disabled={started}
                  onClick={() =>
                    onEditExercise(exercise.name)
                  }
                >
                  Edit Exercise Mapping
                </button>
                
                {/* Exercise availability is fixed for the duration of a session */}
                <input
                  type="checkbox"
                  checked={exercise.enabled}
                  disabled={started}
                  onChange={() =>
                    onToggleExercise(exercise.name)
                  }
                />
              </div>
            ))}
          </div>
        </div>
      </div>
      
      {/* Toggle between starting a new session and ending the current one */}
      <button
        className={
          started
            ? styles.endBtn
            : styles.startBtn
        }
        onClick={onSessionToggle}
      >
        {started ? "End Session" : "Start Session"}
      </button>
    </div>
  );
}

export default ExerciseSidebar;
