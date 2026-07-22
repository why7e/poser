import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import Header from "./Header.jsx";
import { toPynputKey, formatKeyDisplay } from "../utils/pynputKey.js";
import saveExercisesIcon from "../assets/saveExercisesIcon.png";
import backIcon from "../assets/back-icon.png";
import styles from "../styles/SettingsPage.module.css";

const DETECTION_GROUPS = [
  {
    id: "left_upper",
    label: "Upper Left Limb",
    joints: [
      { id: 11, label: "Left Shoulder" },
      { id: 13, label: "Left Elbow" },
      { id: 15, label: "Left Wrist" },
    ],
  },
  {
    id: "right_upper",
    label: "Upper Right Limb",
    joints: [
      { id: 12, label: "Right Shoulder" },
      { id: 14, label: "Right Elbow" },
      { id: 16, label: "Right Wrist" },
    ],
  },
  {
    id: "left_lower",
    label: "Lower Left Limb",
    joints: [
      { id: 23, label: "Left Hip" },
      { id: 25, label: "Left Knee" },
      { id: 27, label: "Left Ankle" },
    ],
  },
  {
    id: "right_lower",
    label: "Lower Right Limb",
    joints: [
      { id: 24, label: "Right Hip" },
      { id: 26, label: "Right Knee" },
      { id: 28, label: "Right Ankle" },
    ],
  },
];

function SettingsPage() {
  const navigate = useNavigate();
  const [searchParams] = useSearchParams();
  const poseFromUrl = searchParams.get("pose");

  const [poseId, setPoseId] = useState("");
  const [exerciseName, setExerciseName] = useState("");
  const [keystroke, setKeystroke] = useState("");
  const [toleranceDeg, setToleranceDeg] = useState(20);
  const [minMatchRatio, setMinMatchRatio] = useState(0.85);
  const [holdDuration, setHoldDuration] = useState(5);
  const [imageUrl, setImageUrl] = useState("");
  const [message, setMessage] = useState("");
  const [detectingKey, setDetectingKey] = useState(false);
  const [loading, setLoading] = useState(true);
  const [selectedJoints, setSelectedJoints] = useState([]);
  const [openGroups, setOpenGroups] = useState(() => new Set());

  async function loadPose(poseHint) {
    setLoading(true);
    setMessage("");

    try {
      const listRes = await fetch("/poses");
      const listData = await listRes.json();
      const poses = listData.poses ?? [];

      if (poses.length === 0) {
        setMessage("No saved pose yet. Complete calibration first.");
        setLoading(false);
        return;
      }

      const matched = poseHint && poses.some((p) => p.name === poseHint);
      const name = matched ? poseHint : poses[poses.length - 1].name;
      const detailRes = await fetch(`/poses/${encodeURIComponent(name)}`);
      const pose = await detailRes.json();

      if (!detailRes.ok) {
        throw new Error(pose.detail || "Could not load pose.");
      }

      setPoseId(pose.name);
      setExerciseName(pose.name);
      setKeystroke(pose.keystroke ?? "");
      setToleranceDeg(pose.tolerance_deg);
      setMinMatchRatio(pose.min_match_ratio);
      setImageUrl(
        pose.image ? `/${pose.image}?v=${Date.now()}` : "",
      );
    } catch (err) {
      setMessage(err.message || "Could not load settings.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadPose(poseFromUrl);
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
      setMessage("No pose to save.");
      return;
    }

    const res = await fetch(`/poses/${encodeURIComponent(poseId)}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        new_name: exerciseName.trim(),
        keystroke: keystroke || null,
        tolerance_deg: toleranceDeg,
        min_match_ratio: minMatchRatio,
      }),
    });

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
    setImageUrl(data.image ? `/${data.image}` : "");
    navigate("/");
  }

  const toleranceFill = `${(toleranceDeg / 45) * 100}%`;
  const ratioFill = `${((minMatchRatio - 0.5) / 0.5) * 100}%`;
  const holdFill = `${((holdDuration - 1) / 9) * 100}%`;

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

  function getGroupSelectedCount(group) {
    return group.joints.filter((joint) => selectedJoints.includes(joint.id))
      .length;
  }

  function isGroupFullySelected(group) {
    return group.joints.every((joint) => selectedJoints.includes(joint.id));
  }

  function toggleJoint(jointId) {
    setSelectedJoints((current) =>
      current.includes(jointId)
        ? current.filter((id) => id !== jointId)
        : [...current, jointId],
    );
  }

  function toggleGroupSelectAll(group) {
    const jointIds = group.joints.map((joint) => joint.id);
    setSelectedJoints((current) => {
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

            {imageUrl ? (
              <img className={styles.poseImage} src={imageUrl} alt="Start pose" />
            ) : (
              <div className={styles.posePlaceholderBox} aria-label="Start pose not recorded">
                <span>Not recorded</span>
              </div>
            )}
            <p className={styles.poseLabel}>Start Pose</p>

            {imageUrl ? (
              <img className={styles.poseImage} src={imageUrl} alt="Target pose" />
            ) : (
              <p className={styles.imagePlaceholder}>No image saved</p>
            )}
            <p className={styles.poseLabel}>Target Pose</p>
          </div>

          <div className={styles.rightLower}>
            <div className={`${styles.box} ${styles.detectionBox}`}>
              <h2 className={styles.boxTitle}>Detection Area</h2>
              <div className={styles.detectionGrid}>
                {DETECTION_GROUPS.map((group) => {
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
                              checked={selectedJoints.includes(joint.id)}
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

              <div className={styles.sliderBlock}>
                <div className={styles.sliderGroup}>
                  <p className={styles.sliderLabel}>Hold Duration (Seconds)</p>
                  <input
                    className={styles.slider}
                    type="range"
                    min="1"
                    max="10"
                    step="1"
                    value={holdDuration}
                    onChange={(e) => setHoldDuration(Number(e.target.value))}
                    disabled={!poseId}
                    style={{ "--fill": holdFill }}
                  />
                  <div className={styles.sliderTicks}>
                    <span>1</span>
                    <span>{holdDuration}</span>
                    <span>10</span>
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
          onClick={() => navigate("/calibration")}
        >
          <img src={backIcon} alt="go back" />
        </button>
      </main>
    </div>
  );
}

export default SettingsPage;
