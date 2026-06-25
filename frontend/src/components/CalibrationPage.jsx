import { useState } from "react";
import styles from '../styles/CalibrationPage.module.css'
import { BACKEND_PORT } from '../constants.jsx';

function CalibrationPage() {
  const [mirror, setMirror] = useState(false);
  const [streamError, setStreamError] = useState(false);
  const [streamUrl, setStreamUrl] = useState(`http://localhost:${BACKEND_PORT}/video`);

  const reconnect = () => {
    setStreamError(false);
    setStreamUrl(`http://localhost:${BACKEND_PORT}/video?time=${Date.now()}`);
  };

  const quitApp = async () => {
    try {
      await fetch(`http://localhost:${BACKEND_PORT}/quit`, {
        method: "POST",
      });

      if (!response.ok) {
        throw new Error("Server returned an error.");
      }

    } catch (err) {
      console.error("Failed to quit application:", err);
    }
  };

  return (
    <>
      <div className={styles.topbar}>
        <div className={styles.topbarLeft}>
          <span className={styles.appName}>Human Controller</span>
        </div>
      </div>

      <div className={styles.main}>
        <div className={styles.videoPanel}>
          {!streamError && (
            <img
              id="stream"
              src={streamUrl}
              alt="camera stream"
              className={mirror ? styles.mirror : ""}
              onError={() => setStreamError(true)}
            />
          )}

          {streamError && (
            <div className={styles.noStream}>
              <p>No stream — is the server running?</p>
              <p>http://localhost:8000/video</p>
            </div>
          )}
        </div>

          <div className={styles.btnGroup}>
            <button className={styles.btn} onClick={reconnect}>
              ↺ Reconnect
            </button>

            <button className={`${styles.btn} ${styles.quit}`} onClick={quitApp}>
              ⏻ Quit
            </button>
          </div>
        </div>
    </>
  );
}

export default CalibrationPage;