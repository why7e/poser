import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import Header from "./Header.jsx";
import { toPynputKey, formatKeyDisplay } from "../utils/pynputKey.js";
import { BACKEND_PORT } from "../constants.jsx";
import saveExercisesIcon from "../assets/saveExercisesIcon.png";
import backIcon from "../assets/back-icon.png";
import styles from "../styles/SettingsPage.module.css";

const DETECTION_GROUP_META = [
  { id: "left_upper", label: "Upper Left Limb" },
  { id: "right_upper", label: "Upper Right Limb" },
  { id: "left_lower", label: "Lower Left Limb" },
  { id: "right_lower", label: "Lower Right Limb" },
];

function exerciseImageUrl(imagePath) {
  if (!imagePath) return "";
  const path = imagePath.startsWith("/") ? imagePath.slice(1) : imagePath;
  return `http://localhost:${BACKEND_PORT}/${path}?v=${Date.now()}`;
}

function SettingsPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const poseFromUrl = searchParams.get("pose");

  const [poseId, setPoseId] = useState("");
  const [exerciseName, setExerciseName] = useState("");
  const [keystroke, setKeystroke] = useState("");
  const [toleranceDeg, setToleranceDeg] = useState(20);
  const [minMatchRatio, setMinMatchRatio] = useState(0.85);
  const [startImageUrl, setStartImageUrl] = useState("");
  const [targetImageUrl, setTargetImageUrl] = useState("");
  const [message, setMessage] = useState("");
  const [detectingKey, setDetectingKey] = useState(false);
  const [loading, setLoading] = useState(true);
  // null = full body (all joints), same as Add New Exercise page
  const [selectedJoints, setSelectedJoints] = useState(null);
  const [landmarks, setLandmarks] = useState([]);
  const [openGroups, setOpenGroups] = useState(() => new Set());

  const detectionGroups = DETECTION_GROUP_META.map((group) => ({
    ...group,
    joints: landmarks
      .filter((landmark) => landmark.group === group.id)
      .map((landmark) => ({
        id: landmark.id,
        label: landmark.label,
      })),
  }));

  async function loadExercise(exerciseHint) {
    setLoading(true);
    setMessage("");

    try {
      const listRes = await fetch(`http://localhost:${BACKEND_PORT}/exercises`);
      const listData = await listRes.json();
      const exercises = listData.exercises ?? [];

      if (exercises.length === 0) {
        setMessage("No saved exercise yet. Complete calibration first.");
        setLoading(false);
        return;
      }

      const matched =
        exerciseHint && exercises.some((e) => e.name === exerciseHint);
      const name = matched ? exerciseHint : exercises[exercises.length - 1].name;
      const detailRes = await fetch(
        `http://localhost:${BACKEND_PORT}/exercises/${encodeURIComponent(name)}`,
      );
      const exercise = await detailRes.json();

      if (!detailRes.ok) {
        throw new Error(exercise.detail || "Could not load exercise.");
      }

      setPoseId(exercise.name);
      setExerciseName(exercise.name);
      setKeystroke(exercise.keystroke ?? "");
      setToleranceDeg(exercise.tolerance_deg ?? 20);
      setMinMatchRatio(exercise.min_match_ratio ?? 0.85);
      setStartImageUrl(exerciseImageUrl(exercise.start_pose?.image));
      setTargetImageUrl(exerciseImageUrl(exercise.target_pose?.image));
      // null means full body; otherwise use the saved joint ID list
      setSelectedJoints(
        exercise.selected_landmarks === undefined
          ? null
          : exercise.selected_landmarks,
      );
    } catch (err) {
      setMessage(err.message || "Could not load settings.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    async function fetchLandmarks() {
      try {
        const response = await fetch(
          `http://localhost:${BACKEND_PORT}/landmarks`,
        );
        if (!response.ok) {
          throw new Error("Failed to load joints.");
        }
        const data = await response.json();
        setLandmarks(data.landmarks ?? []);
      } catch (err) {
        console.error("Failed to load landmarks:", err);
      }
    }

    fetchLandmarks();
  }, []);

  useEffect(() => {
    loadExercise(poseFromUrl);
  }, [poseFromUrl]);

  useEffect(() => {
    if (!detectingKey) return;

    const handleKeyDown = (event) => {
      if (event.target.tagName === "INPUT") return;

      const pynputKey = toPynputKey(event);
      if (!pynputKey) {
        setMessage(`Unsupported key: ${event.key}`);
        return;
      }

      setKeystroke(pynputKey);
      setDetectingKey(false);
      setMessage("");
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [detectingKey]);

  async function handleSave() {
    if (!poseId) {
      setMessage("No exercise to save.");
      return;
    }

    const res = await fetch(
      `http://localhost:${BACKEND_PORT}/exercises/${encodeURIComponent(poseId)}`,
      {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          new_name: exerciseName.trim(),
          keystroke: keystroke || null,
          tolerance_deg: toleranceDeg,
          min_match_ratio: minMatchRatio,
          selected_landmarks: selectedJoints,
        }),
      },
    );

    const data = await res.json();
    if (!res.ok) {
      setMessage(data.detail || "Save failed.");
      return;
    }

    setPoseId(data.name);
    setExerciseName(data.name);
    setKeystroke(data.keystroke ?? "");
    setToleranceDeg(data.tolerance_deg);
    setMinMatchRatio(data.min_match_ratio);
    setStartImageUrl(exerciseImageUrl(data.start_pose?.image));
    setTargetImageUrl(exerciseImageUrl(data.target_pose?.image));
    setSelectedJoints(
      data.selected_landmarks === undefined ? null : data.selected_landmarks,
    );
    navigate("/session");
  }

  const toleranceFill = `${(toleranceDeg / 45) * 100}%`;
  const ratioFill = `${((minMatchRatio - 0.5) / 0.5) * 100}%`;

  function toggleGroupOpen(groupId) {
    setOpenGroups((current) => {
      const next = new Set(current);
      if (next.has(groupId)) {
        next.delete(groupId);
      } else {
        next.add(groupId);
      }
      return next;
    });
  }

  function isJointSelected(jointId) {
    if (selectedJoints === null) return true;
    return selectedJoints.includes(jointId);
  }

  function getGroupSelectedCount(group) {
    if (selectedJoints === null) return group.joints.length;
    return group.joints.filter((joint) => selectedJoints.includes(joint.id))
      .length;
  }

  function isGroupFullySelected(group) {
    if (selectedJoints === null) return true;
    return (
      group.joints.length > 0 &&
      group.joints.every((joint) => selectedJoints.includes(joint.id))
    );
  }

  function toggleJoint(jointId) {
    setSelectedJoints((current) => {
      if (current === null) {
        return landmarks
          .map((landmark) => landmark.id)
          .filter((id) => id !== jointId);
      }
      if (current.includes(jointId)) {
        return current.filter((id) => id !== jointId);
      }
      return [...current, jointId];
    });
  }

  function toggleGroupSelectAll(group) {
    const jointIds = group.joints.map((joint) => joint.id);
    setSelectedJoints((current) => {
      if (current === null) {
        const allIds = landmarks.map((landmark) => landmark.id);
        return allIds.filter((id) => !jointIds.includes(id));
      }
      if (jointIds.every((id) => current.includes(id))) {
        return current.filter((id) => !jointIds.includes(id));
      }
      return [...new Set([...current, ...jointIds])];
    });
  }

  return (
    <div className={styles.page}>
      <Header variant="blue" />

      <main className={styles.main}>
        {(loading || message) && (
          <div className={styles.messagePopup} role="status">
            <div className={styles.messageRow}>
              <span className={styles.messageText}>
                {loading ? "Loading..." : message}
              </span>
              {message && !loading && (
                <button
                  type="button"
                  className={styles.messageClose}
                  onClick={() => setMessage("")}
                  aria-label="Dismiss message"
                >
                  ×
                </button>
              )}
            </div>
          </div>
        )}

        <div className={styles.columns}>
          <div className={`${styles.box} ${styles.topLeftBox}`}>
            <h2 className={styles.boxTitle}>Exercise Name</h2>
            <input
              className={styles.fieldInput}
              type="text"
              value={exerciseName}
              onChange={(e) => setExerciseName(e.target.value)}
              disabled={!poseId}
            />
          </div>

          <div className={`${styles.box} ${styles.topRightBox}`}>
            <h2 className={styles.boxTitle}>Key Binding</h2>
            <button
              type="button"
              className={styles.fieldInput}
              onClick={() => setDetectingKey(true)}
              disabled={!poseId}
            >
              {detectingKey
                ? "Press a key..."
                : formatKeyDisplay(keystroke) || "Click to set key"}
            </button>
          </div>

          <div className={styles.calibrationSection}>
            <h2 className={styles.sectionTitle}>Current Calibration</h2>

            <div
              className={`${styles.poseFrame} ${
                !startImageUrl ? styles.poseFrameEmpty : ""
              }`}
              aria-label={!startImageUrl ? "Start pose not recorded" : undefined}
            >
              {startImageUrl ? (
                <img className={styles.poseImage} src={startImageUrl} alt="Start pose" />
              ) : (
                <span className={styles.posePlaceholderText}>Not recorded</span>
              )}
            </div>
            <p className={styles.poseLabel}>Start Pose</p>

            <div
              className={`${styles.poseFrame} ${
                !targetImageUrl ? styles.poseFrameEmpty : ""
              }`}
            >
              {targetImageUrl ? (
                <img className={styles.poseImage} src={targetImageUrl} alt="Target pose" />
              ) : (
                <span className={styles.posePlaceholderText}>No image saved</span>
              )}
            </div>
            <p className={styles.poseLabel}>Target Pose</p>
          </div>

          <div className={styles.rightLower}>
            <div className={`${styles.box} ${styles.detectionBox}`}>
              <h2 className={styles.boxTitle}>Detection Area</h2>
              <div className={styles.detectionGrid}>
                {detectionGroups.map((group) => {
                  const selectedCount = getGroupSelectedCount(group);
                  const isOpen = openGroups.has(group.id);

                  return (
                    <div
                      key={group.id}
                      className={`${styles.limbCard} ${
                        isOpen ? styles.limbCardOpen : ""
                      }`}
                    >
                      <button
                        type="button"
                        className={styles.limbHeader}
                        onClick={() => toggleGroupOpen(group.id)}
                        disabled={!poseId}
                        aria-expanded={isOpen}
                      >
                        <span className={styles.limbTitle}>
                          {selectedCount}/{group.joints.length} {group.label}
                        </span>
                        <svg
                          className={styles.limbArrow}
                          viewBox="0 0 10 6"
                          width="10"
                          height="6"
                          aria-hidden="true"
                        >
                          <path d="M0 0l5 6 5-6z" fill="currentColor" />
                        </svg>
                      </button>

                      <div className={styles.limbOptions}>
                        <label className={styles.jointOption}>
                          <input
                            type="checkbox"
                            checked={isGroupFullySelected(group)}
                            onChange={() => toggleGroupSelectAll(group)}
                            disabled={!poseId}
                          />
                          <span>Select All</span>
                        </label>
                        {group.joints.map((joint) => (
                          <label key={joint.id} className={styles.jointOption}>
                            <input
                              type="checkbox"
                              checked={isJointSelected(joint.id)}
                              onChange={() => toggleJoint(joint.id)}
                              disabled={!poseId}
                            />
                            <span>{joint.label}</span>
                          </label>
                        ))}
                      </div>
                    </div>
                  );
                })}
              </div>
            </div>

            <div className={`${styles.box} ${styles.sensitivityBox}`}>
              <h2 className={styles.boxTitle}>Sensitivity Thresholds</h2>

              <div className={styles.sensitivitySliders}>
                <div className={styles.sliderBlock}>
                  <div className={styles.sliderGroup}>
                    <p className={styles.sliderLabel}>Joint Angle Tolerance Ranges</p>
                    <input
                      className={styles.slider}
                      type="range"
                      min="0"
                      max="45"
                      value={toleranceDeg}
                      onChange={(e) => setToleranceDeg(Number(e.target.value))}
                      disabled={!poseId}
                      style={{ "--fill": toleranceFill }}
                    />
                    <div className={styles.sliderTicks}>
                      <span>±0°</span>
                      <span>±{toleranceDeg}°</span>
                      <span>±45°</span>
                    </div>
                  </div>
                </div>

                <div className={styles.sliderBlock}>
                  <div className={styles.sliderGroup}>
                    <p className={styles.sliderLabel}>Match Ratio</p>
                    <input
                      className={styles.slider}
                      type="range"
                      min="0.5"
                      max="1"
                      step="0.01"
                      value={minMatchRatio}
                      onChange={(e) => setMinMatchRatio(Number(e.target.value))}
                      disabled={!poseId}
                      style={{ "--fill": ratioFill }}
                    />
                    <div className={styles.sliderTicks}>
                      <span>50%</span>
                      <span>{Math.round(minMatchRatio * 100)}%</span>
                      <span>100%</span>
                    </div>
                  </div>
                </div>
              </div>
            </div>

            <div className={styles.actionButtons}>
              <button
                type="button"
                className={styles.launchBtn}
                onClick={() => navigate("/calibration")}
                disabled={!poseId}
              >
                <span className={styles.playIcon} aria-hidden="true">
                  <svg viewBox="0 0 12 14" width="14" height="16" fill="currentColor">
                    <path d="M0 0v14l12-7z" />
                  </svg>
                </span>
                Start Calibration
              </button>
              <button
                type="button"
                className={styles.saveBtn}
                onClick={handleSave}
                disabled={!poseId}
              >
                <img src={saveExercisesIcon} alt="" className={styles.saveIcon} />
                Save Edits
              </button>
            </div>
          </div>
        </div>

        <button
          type="button"
          className={styles.backBtn}
          onClick={() => navigate("/session")}
        >
          <img src={backIcon} alt="go back" />
        </button>
      </main>
    </div>
  );
}

export default SettingsPage;
