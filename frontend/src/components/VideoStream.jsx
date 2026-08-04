import { useEffect, useState } from "react";
import { BACKEND_PORT } from "../constants.jsx";
import styles from "../styles/VideoStream.module.css";

import fullScreenIcon from "../assets/full-screen-icon.png";
import exitFullScreenIcon from "../assets/exit-full-screen-icon.png";

const VIDEO_FULLSCREEN_EVENT =
  "human-controller:video-fullscreen-change";

/**
 * Function broadcasts a window-level event when the video stream enters or 
 * exits full screen
 * @param {boolean} isFullScreen - whether the stream is currently full screen
 */
function notifyVideoFullscreenChange(isFullScreen) {
  window.dispatchEvent(
    new CustomEvent(VIDEO_FULLSCREEN_EVENT, {
      detail: Boolean(isFullScreen),
    }),
  );
}

/**
 * VideoStream: display the live camera stream from the backend, with
 * reconnect-on-error and full-screen toggling for screen resizing
 * @param {string} title - heading shown above the stream when not full screen
 * @param {ReactNode} headerContent - extra content shown next to the title
 * @param {boolean} showHeader - whether to render the header row at all
 * @param {ReactNode} children - overlay content rendered on top of the stream
 * @param {Function} onLoadFailed - called if the stream image fails to load
 * @param {Function} onFullScreenChange - called with the new full-screen state
 * @param {Function} onReconnect - called when the user clicks reconnect
 */
function VideoStream({
  title = "",
  headerContent = null,
  showHeader = true,
  children,
  onLoadFailed,
  onFullScreenChange,
  onReconnect,
}) {
  const [streamError, setStreamError] = useState(false);
  const [streamUrl, setStreamUrl] = useState(
    `http://localhost:${BACKEND_PORT}/video`,
  );

  const [isFullScreen, setIsFullScreen] = useState(false);

  // Restores global controls if this view is removed while fullscreen.
  useEffect(() => {
    return () => {
      notifyVideoFullscreenChange(false);
    };
  }, []);

  /**
   * Function clears the current stream error and re-requests the stream 
   * with a cache-busting query param, forcing the stream to reload
   */
  const reconnect = () => {
    setStreamError(false);
    onReconnect?.();
    setStreamUrl(`http://localhost:${BACKEND_PORT}/video?time=${Date.now()}`);
  };

  /**
   * Function toggles full-screen display of the stream and notifies both 
   * the parent component and any listeners of the global fullscreen event.
   */
  const toggleFullScreen = () => {
    const next = !isFullScreen;
    setIsFullScreen(next);
    onFullScreenChange?.(next);
    notifyVideoFullscreenChange(next);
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
        <div>{children}</div>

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
