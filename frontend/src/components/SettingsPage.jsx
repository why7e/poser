// import { useEffect, useState } from "react";
// import { useNavigate, useSearchParams } from "react-router-dom";
// import Header from "./Header.jsx";
// import { toPynputKey, formatKeyDisplay } from "../utils/pynputKey.js";
// import saveExercisesIcon from "../assets/saveExercisesIcon.png";
// import backIcon from "../assets/back-icon.png";
// import styles from "../styles/SettingsPage.module.css";

// function SettingsPage() {
//   const navigate = useNavigate();
//   const [searchParams] = useSearchParams();
//   const exerciseFromUrl = searchParams.get("exercise");

//   const [poseId, setPoseId] = useState("");
//   const [exerciseName, setExerciseName] = useState("");
//   const [keystroke, setKeystroke] = useState("");
//   const [toleranceDeg, setToleranceDeg] = useState(20);
//   const [minMatchRatio, setMinMatchRatio] = useState(0.85);
//   const [imageUrl, setImageUrl] = useState("");
//   const [message, setMessage] = useState("");
//   const [detectingKey, setDetectingKey] = useState(false);
//   const [loading, setLoading] = useState(true);

//   async function loadExercise(poseHint) {
//     setLoading(true);
//     setMessage("");

//     try {
//       const listRes = await fetch("/exercises");
//       const listData = await listRes.json();
//       const exercises = listData.exercises ?? [];

//       if (exercises.length === 0) {
//         setMessage("No saved exercise yet. Complete calibration first.");
//         setLoading(false);
//         return;
//       }

//       const matched = poseHint && exercises.some((p) => p.name === poseHint);
//       const name = matched ? poseHint : exercises[exercises.length - 1].name;
//       const detailRes = await fetch(`/exercises/${encodeURIComponent(name)}`);
//       const pose = await detailRes.json();

//       if (!detailRes.ok) {
//         throw new Error(pose.detail || "Could not load pose.");
//       }

//       setPoseId(pose.name);
//       setExerciseName(pose.name);
//       setKeystroke(pose.keystroke ?? "");
//       setToleranceDeg(pose.tolerance_deg);
//       setMinMatchRatio(pose.min_match_ratio);
//       setImageUrl(
//         pose.image ? `/${pose.image}?v=${Date.now()}` : "",
//       );
//     } catch (err) {
//       setMessage(err.message || "Could not load settings.");
//     } finally {
//       setLoading(false);
//     }
//   }

//   useEffect(() => {
//     loadExercise(poseFromUrl);
//   }, [poseFromUrl]);

//   useEffect(() => {
//     if (!detectingKey) return;

//     const handleKeyDown = (event) => {
//       if (event.target.tagName === "INPUT") return;

//       const pynputKey = toPynputKey(event);
//       if (!pynputKey) {
//         setMessage(`Unsupported key: ${event.key}`);
//         return;
//       }

//       setKeystroke(pynputKey);
//       setDetectingKey(false);
//       setMessage("");
//     };

//     window.addEventListener("keydown", handleKeyDown);
//     return () => window.removeEventListener("keydown", handleKeyDown);
//   }, [detectingKey]);

//   async function handleSave() {
//     if (!poseId) {
//       setMessage("No pose to save.");
//       return;
//     }

//     const res = await fetch(`/exercises/${encodeURIComponent(poseId)}`, {
//       method: "PATCH",
//       headers: { "Content-Type": "application/json" },
//       body: JSON.stringify({
//         new_name: exerciseName.trim(),
//         keystroke: keystroke || null,
//         tolerance_deg: toleranceDeg,
//         min_match_ratio: minMatchRatio,
//       }),
//     });

//     const data = await res.json();
//     if (!res.ok) {
//       setMessage(data.detail || "Save failed.");
//       return;
//     }

//     setPoseId(data.name);
//     setExerciseName(data.name);
//     setKeystroke(data.keystroke ?? "");
//     setToleranceDeg(data.tolerance_deg);
//     setMinMatchRatio(data.min_match_ratio);
//     setImageUrl(data.image ? `/${data.image}` : "");
//     navigate("/");
//   }

//   const toleranceFill = `${(toleranceDeg / 45) * 100}%`;
//   const ratioFill = `${((minMatchRatio - 0.5) / 0.5) * 100}%`;

//   return (
//     <div className={styles.page}>
//       <Header variant="blue" />

//       <main className={styles.main}>
//         {(loading || message) && (
//           <div className={styles.messagePopup} role="status">
//             <div className={styles.messageRow}>
//               <span className={styles.messageText}>
//                 {loading ? "Loading..." : message}
//               </span>
//               {message && !loading && (
//                 <button
//                   type="button"
//                   className={styles.messageClose}
//                   onClick={() => setMessage("")}
//                   aria-label="Dismiss message"
//                 >
//                   ×
//                 </button>
//               )}
//             </div>
//           </div>
//         )}

//         <div className={styles.columns}>
//           <div className={`${styles.box} ${styles.topLeftBox}`}>
//             <h2 className={styles.boxTitle}>Exercise Name</h2>
//             <input
//               className={styles.fieldInput}
//               type="text"
//               value={exerciseName}
//               onChange={(e) => setExerciseName(e.target.value)}
//               disabled={!poseId}
//             />
//           </div>

//           <div className={`${styles.box} ${styles.topRightBox}`}>
//             <h2 className={styles.boxTitle}>Key Binding</h2>
//             <button
//               type="button"
//               className={styles.fieldInput}
//               onClick={() => setDetectingKey(true)}
//               disabled={!poseId}
//             >
//               {detectingKey
//                 ? "Press a key..."
//                 : formatKeyDisplay(keystroke) || "Click to set key"}
//             </button>
//           </div>

//           <div className={styles.calibrationSection}>
//             <h2 className={styles.sectionTitle}>Current Calibration</h2>
//             {imageUrl ? (
//               <img className={styles.poseImage} src={imageUrl} alt="Target pose" />
//             ) : (
//               <p className={styles.imagePlaceholder}>No image saved</p>
//             )}
//             <p className={styles.poseLabel}>Target Pose</p>
//           </div>

//           <div className={styles.rightLower}>
//             <div className={styles.box}>
//               <h2 className={styles.boxTitle}>Sensitivity Thresholds</h2>

//               <div className={styles.sliderBlock}>
//                 <div className={styles.sliderGroup}>
//                   <p className={styles.sliderLabel}>Joint Angle Tolerance Ranges</p>
//                   <input
//                     className={styles.slider}
//                     type="range"
//                     min="0"
//                     max="45"
//                     value={toleranceDeg}
//                     onChange={(e) => setToleranceDeg(Number(e.target.value))}
//                     disabled={!poseId}
//                     style={{ "--fill": toleranceFill }}
//                   />
//                   <div className={styles.sliderTicks}>
//                     <span>±0°</span>
//                     <span>±{toleranceDeg}°</span>
//                     <span>±45°</span>
//                   </div>
//                 </div>
//               </div>

//               <div className={styles.sliderBlock}>
//                 <div className={styles.sliderGroup}>
//                   <p className={styles.sliderLabel}>Match Ratio</p>
//                   <input
//                     className={styles.slider}
//                     type="range"
//                     min="0.5"
//                     max="1"
//                     step="0.01"
//                     value={minMatchRatio}
//                     onChange={(e) => setMinMatchRatio(Number(e.target.value))}
//                     disabled={!poseId}
//                     style={{ "--fill": ratioFill }}
//                   />
//                   <div className={styles.sliderTicks}>
//                     <span>50%</span>
//                     <span>{Math.round(minMatchRatio * 100)}%</span>
//                     <span>100%</span>
//                   </div>
//                 </div>
//               </div>
//             </div>

//             <div className={styles.actionButtons}>
//               <button
//                 type="button"
//                 className={styles.launchBtn}
//                 onClick={() => navigate("/calibration")}
//                 disabled={!poseId}
//               >
//                 ↺ Redo Calibration
//               </button>
//               <button
//                 type="button"
//                 className={styles.saveBtn}
//                 onClick={handleSave}
//                 disabled={!poseId}
//               >
//                 <img src={saveExercisesIcon} alt="" className={styles.saveIcon} />
//                 Save Edits
//               </button>
//             </div>
//           </div>
//         </div>

//         <button
//           type="button"
//           className={styles.backBtn}
//           onClick={() => navigate("/calibration")}
//         >
//           <img src={backIcon} alt="go back" />
//         </button>
//       </main>
//     </div>
//   );
// }

// export default SettingsPage;
