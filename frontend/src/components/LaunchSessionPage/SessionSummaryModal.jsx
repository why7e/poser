import modalStyles from "../../styles/Modal.module.css";

function SessionSummaryModal({
  open,
  summary,
  isDownloading,
  onClose,
  onDownload,
}) {
  if (!open) return null;

  return (
    <div
      className={modalStyles.modalOverlay}
      onMouseDown={(event) => {
        if (event.target === event.currentTarget) {
          onClose();
        }
      }}
    >
      <div className={modalStyles.modal}>
        <h2 className={modalStyles.modalTitle}>
          Congratulations!
        </h2>

        <p className={modalStyles.modalDescription}>
          You&apos;ve completed a session.
        </p>

        <div className={modalStyles.summaryStatistics}>
          <span>Total repetitions</span>
          <strong>
            {summary?.total_hits ?? 0}
          </strong>
        </div>

        {summary?.target_hits &&
          Object.keys(summary.target_hits).length > 0 && (
          <div className={modalStyles.exerciseSummary}>
            <h3>Exercise Summary</h3>

            {Object.entries(summary.target_hits).map(
              ([exercise, reps]) => (
                <div
                  key={exercise}
                  className={
                    modalStyles.exerciseSummaryRow
                  }
                >
                  <span>{exercise}</span>
                  <strong>{reps}</strong>
                </div>
              ),
            )}
          </div>
        )}

        <div className={modalStyles.modalActions}>
          <button
            className={modalStyles.cancelButton}
            onClick={onClose}
          >
            Close
          </button>

          <button
            className={modalStyles.downloadReportButton}
            disabled={isDownloading}
            onClick={onDownload}
          >
            {isDownloading
              ? "Preparing Report..."
              : "Download Report"}
          </button>
        </div>
      </div>
    </div>
  );
}

export default SessionSummaryModal;
