import { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { BACKEND_PORT } from "../constants.jsx";

// check if poses
import { poses as savedPoses } from "../../../poses.json";

import styles from "../styles/LaunchSessionPage.module.css";
import logo from "../assets/logo.png";
import activeIcon from "../assets/active-icon.png";
import inactiveIcon from "../assets/inactive-icon.png";
import backIcon from "../assets/back-icon.png";
import fullScreenIcon from "../assets/full-screen-icon.png";
import exitFullScreenIcon from "../assets/exit-full-screen-icon.png";


function LaunchSessionPage() {
  const navigate = useNavigate();

  const [started, setStarted] = useState(false);
  const [isFullScreen, setIsFullScreen] = useState(false);

  const [streamError, setStreamError] = useState(false);
  const [streamUrl, setStreamUrl] = useState(
    `http://localhost:${BACKEND_PORT}/video`
  );

  // List of poses
  const [poses, setPoses] = useState([]);
  
  // Name of matched pose if any 
  const [matchedPose, setMatchedPose] = useState(null);
  
  // Retrieve the previously saved poses from json file in root on page load
  useEffect(() => {
    setPoses(
      savedPoses.map((p) => ({
        name: p.name,
        keystroke: p.keystroke,
        enabled: true,
      }))
    );
  }, []);

  // TO D0: Check if the stream img matches any of the savedPoses 
  // (that are enabled in the sidebar) for every frame 
  // and display a "Matched" text if found for a particular pose
  // set up the server.py pose matcher 
  const pollRef = useRef(null);

  // When in active session, poll the backend for the current match result
  // so can show "Matched: <exercise name>" feedback in the camera preview.
  useEffect(() => {
    if (!started) {
      setMatchedPose(null);
      if (pollRef.current) clearInterval(pollRef.current);
      return;
    }

    const poll = async () => {
      try {
        const res = await fetch(`http://localhost:${BACKEND_PORT}/match`);
        if (!res.ok) {
          throw new Error("Failed to fetch match status");
        }
        const data = await res.json();
        setMatchedPose(data.matched ? data.name : null);
      } catch (err) {
        console.error("Match polling failed:", err);
      }
    };

    poll();
    pollRef.current = setInterval(poll, 500);
    return () => clearInterval(pollRef.current);
  }, [started]);


  const reconnect = () => {
    setStreamError(false);
    setStreamUrl(`http://localhost:${BACKEND_PORT}/video?time=${Date.now()}`);
  };

  const togglePose = (name) => {
    setPoses((prev) =>
      prev.map((ex) =>
        ex.name === name ? { ...ex, enabled: !ex.enabled } : ex
      )
    );
  };

  const handleSessionToggle = () => {
    setStarted((prev) => !prev);
  };

  const toggleFullScreen = () => {
    setIsFullScreen((prev) => !prev);
  };

  return (
    <div className={styles.sessionPage}>
      {!isFullScreen && (
        <div className={styles.header}>
          <button className={styles.headerLeft} onClick={() => navigate("/")}>
            <img className={styles.headerImg} src={logo} alt="logo"/>
            <p className={styles.logoName}>
              Human Controller
            </p>
          </button>
        </div>
      )}

      <div className={isFullScreen ? styles.mainFullScreen : styles.main}>
        {!isFullScreen && (
          <h1 className={styles.heading}>{started ? "Session In Progress" : "Ready to Launch"}</h1>
        )}
        <div className={isFullScreen ? styles.contentFullScreen : styles.content}>
          <div
            className={
              isFullScreen ? styles.videoSectionFullScreen : styles.videoSection
            }
          >
            {!isFullScreen && (
              <div className={styles.videoHeader}>
                <h2>Camera Preview</h2>
                <div className={styles.statusBar}>
                  <p>Status: {started ? "Active" : "Inactive"}</p>
                  <img
                    className={styles.statusIcon}
                    src={started ? activeIcon : inactiveIcon}
                    alt={started ? "green active dot" : "red inactive dot"}
                  />
                </div>
              </div>
            )}

            <div
              className={
                isFullScreen
                  ? styles.videoStreamViewFullScreen
                  : styles.videoStreamView
              }
            >
              {!streamError ? (
                <img
                  id="stream"
                  src={streamUrl}
                  alt="camera stream"
                  className={styles.streamImg}
                  onError={() => setStreamError(true)}
                />
              ) : (
                <div className={styles.noStream}>
                  <p>No stream connected yet. Is the server running?</p>
                  <button className={styles.reconnectBtn} onClick={reconnect}>
                    ↺ Reconnect
                  </button>
                </div>
              )}

              {started && matchedPose && (
                <div className={styles.matchedBadge}>
                  Matched: {matchedPose}
                </div>
              )}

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
          
          {!isFullScreen && (
            <div className={styles.sideBar}>
              <div className={styles.poseList}>
                <h2 className={styles.sideBarHeading}>Active Poses</h2>

                <div className={styles.poseCards}>
                  {/* If no poses calibrated direct user to calibration page */}
                  {poses.length === 0 && (
                    <p className={styles.emptyState}>
                      No saved poses yet. Click &thinsp;
                      <span 
                        className={styles.emptyStateLink}
                        onClick={() => navigate("/calibration")}>
                        here
                      </span> 
                      &thinsp; to go to calibration page.
                    </p>
                  )}

                  {/* Otherwise show the "pose" mappings in sidebar */}
                  {poses.map((pose) => (
                    <div
                      key={pose.name}
                      className={`${styles.pose} ${
                        matchedPose === pose.name ? styles.poseActive : ""
                      } ${started && !pose.enabled ? styles.poseInactive : ""}`}
                    >
                      <h3>{pose.name}</h3>
                      <p>KEY: {pose.keystroke ?? "—"}</p>

                      <input
                        className={started && !pose.enabled ? styles.checkboxInactive : ""}
                        type="checkbox"
                        checked={pose.enabled}
                        onChange={() => togglePose(pose.name)}
                        disabled={started}
                      />
                    </div>
                  ))}
                </div>
              </div>

              <button
                className={started ? styles.endBtn : styles.startBtn}
                onClick={handleSessionToggle}
              >
                {started ? "End Session" : "Start Session"}
              </button>
            </div>
          )}
        </div>

        {!isFullScreen && (
          <button className={styles.backBtn} onClick={() => navigate("/")}>
            <img src={backIcon} alt="go back" />
          </button>
        )}

      </div>

    </div>
  );
}

export default LaunchSessionPage;