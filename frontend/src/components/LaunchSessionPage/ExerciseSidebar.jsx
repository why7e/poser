import styles from "../../styles/LaunchSessionPage.module.css";

function ExerciseSidebar({
  exercises,
  loading,
  error,
  started,
  matchedExercise,
  onToggleExercise,
  onEditExercise,
  onCalibration,
  onSessionToggle,
}) {
  return (
    <div className={styles.sideBar}>
      <div className={styles.exerciseList}>
        <h2 className={styles.sideBarHeading}>
          Active Exercises
        </h2>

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

          {exercises.map((exercise) => (
            <div
              key={exercise.name}
              className={`${styles.exercise}
              ${matchedExercise === exercise.name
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

              <button
                className={styles.editBtn}
                disabled={started}
                onClick={() =>
                  onEditExercise(exercise.name)
                }
              >
                Edit Exercise Mapping
              </button>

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