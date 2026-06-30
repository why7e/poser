import { useState } from "react";
import { BACKEND_PORT } from "../constants.jsx";
import styles from "../styles/VideoStream.module.css";

import fullScreenIcon from "../assets/full-screen-icon.png";
import exitFullScreenIcon from "../assets/exit-full-screen-icon.png";

function VideoStream({
  title,
  headerContent,
  showHeader = true,
  children,
  onLoadFailed,
  onFullScreenChange,
}) {
  const [streamError, setStreamError] = useState(false);
  const [streamUrl, setStreamUrl] = useState(
    `http://localhost:${BACKEND_PORT}/video`,
  );

  const [isFullScreen, setIsFullScreen] = useState(false);

  const reconnect = () => {
    setStreamError(false);
    onReconnect?.();
    setStreamUrl(`http://localhost:${BACKEND_PORT}/video?time=${Date.now()}`);
  };

  const toggleFullScreen = () => {
    setIsFullScreen((prev) => {
      const next = !prev;
      onFullScreenChange?.(next);
      return next;
    });
  };

  return (
    <div
      className={
        isFullScreen ? styles.videoSectionFullScreen : styles.videoSection
      }
    >
      {/* Display video stream header when it's not full screen */}
      {showHeader && !isFullScreen && (
        <div className={styles.videoHeader}>
          <h2>{title}</h2>
          {headerContent}
        </div>
      )}

      <div
        className={
          isFullScreen
            ? styles.videoStreamViewFullScreen
            : styles.videoStreamView
        }
      >
        {/* Display this when there is no video stream connection */}
        {!streamError ? (
          <img
            id="stream"
            src={streamUrl}
            alt="camera stream"
            className={styles.streamImg}
            onError={() => {
              setStreamError(true);
              onLoadFailed?.();
            }}
          />
        ) : (
          <div className={styles.noStream}>
            <p>No stream connected yet. Is the server running?</p>
            <button className={styles.reconnectBtn} onClick={reconnect}>
              ↺ Reconnect
            </button>
          </div>
        )}
        {/* Any children content eg. status bar and countdown text */}
        {children && <div className={styles.overlayContent}>{children}</div>}

        {/* Full screen button */}
        <button
          className={styles.fullScreenBtn}
          onClick={toggleFullScreen}
          aria-label={isFullScreen ? "Exit full screen" : "Enter full screen"}
        >
          <img
            src={isFullScreen ? exitFullScreenIcon : fullScreenIcon}
            alt="change screen view"
          />
        </button>
      </div>
    </div>
  );
}

export default VideoStream;
