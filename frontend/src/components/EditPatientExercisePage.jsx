import { useEffect, useMemo, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import Header from "./Header.jsx";
import { BACKEND_PORT } from "../constants.jsx";
import { toPynputKey } from "../utils/pynputKey.js";
import backIcon from "../assets/back-icon.png";
import styles from "../styles/EditPatientExercisePage.module.css";

const apiUrl = (path) => `http://localhost:${BACKEND_PORT}${path}`;

function EditPatientExercisePage() {
  const { patientId, exerciseName } = useParams();
  const navigate = useNavigate();
  const encodedPatientId = encodeURIComponent(patientId || "");
  const encodedExerciseName = encodeURIComponent(exerciseName || "");
  const detailsPath = `/patient/${encodedPatientId}`;

  const [form, setForm] = useState(null);
  const [landmarks, setLandmarks] = useState([]);
  const [detectingKey, setDetectingKey] = useState(false);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    const controller = new AbortController();

    async function loadEditor() {
      setError("");
      try {
        const [exerciseResponse, landmarksResponse] = await Promise.all([
          fetch(
            apiUrl(
              `/patients/${encodedPatientId}/exercises/${encodedExerciseName}`,
            ),
            { signal: controller.signal },
          ),
          fetch(apiUrl("/landmarks"), { signal: controller.signal }),
        ]);

        if (!exerciseResponse.ok) throw new Error("Unable to load this exercise.");
        if (!landmarksResponse.ok) throw new Error("Unable to load detection joints.");

        const exercise = await exerciseResponse.json();
        const landmarkData = await landmarksResponse.json();
        setLandmarks(landmarkData.landmarks || []);
        setForm({
          name: exercise.name || "",
          keystroke: exercise.keystroke || "",
          toleranceDeg: exercise.tolerance_deg ?? 20,
          minMatchRatio: exercise.min_match_ratio ?? 0.85,
          selectedLandmarks: exercise.selected_landmarks ?? null,
          enabled: exercise.enabled ?? true,
        });
      } catch (requestError) {
        if (requestError.name !== "AbortError") {
          setError(requestError.message || "Unable to load this exercise.");
        }
      }
    }

    loadEditor();
    return () => controller.abort();
  }, [encodedExerciseName, encodedPatientId]);

  useEffect(() => {
    if (!detectingKey) return undefined;

    const handleKeyDown = (event) => {
      event.preventDefault();
      const key = toPynputKey(event);
      if (!key) {
        setError(`Unsupported key: ${event.key}`);
        return;
      }
      setForm((current) => ({ ...current, keystroke: key }));
      setDetectingKey(false);
      setError("");
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [detectingKey]);

  const groupedLandmarks = useMemo(() => {
    return landmarks.reduce((groups, landmark) => {
      const groupName = landmark.group || "other";
      groups[groupName] = [...(groups[groupName] || []), landmark];
      return groups;
    }, {});
  }, [landmarks]);

  const updateForm = (field, value) => {
    setForm((current) => ({ ...current, [field]: value }));
  };

  const toggleLandmark = (landmarkId) => {
    setForm((current) => {
      const selected = current.selectedLandmarks === null
        ? landmarks.map((landmark) => landmark.id)
        : current.selectedLandmarks;
      const next = selected.includes(landmarkId)
        ? selected.filter((id) => id !== landmarkId)
        : [...selected, landmarkId];
      return { ...current, selectedLandmarks: next };
    });
  };

  const saveExercise = async (event) => {
    event.preventDefault();
    const trimmedName = form.name.trim();
    if (!trimmedName) {
      setError("Exercise name is required.");
      return;
    }
    if (form.selectedLandmarks !== null && form.selectedLandmarks.length < 2) {
      setError("Select at least two joints, or choose Full Body.");
      return;
    }

    setSaving(true);
    setError("");
    try {
      const response = await fetch(
        apiUrl(
          `/patients/${encodedPatientId}/exercises/${encodedExerciseName}`,
        ),
        {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({
            new_name: trimmedName,
            keystroke: form.keystroke || null,
            tolerance_deg: Number(form.toleranceDeg),
            min_match_ratio: Number(form.minMatchRatio),
            selected_landmarks: form.selectedLandmarks,
            enabled: form.enabled,
          }),
        },
      );
      const data = await response.json().catch(() => ({}));
      if (!response.ok) {
        throw new Error(data.detail || data.error || "Unable to save this exercise.");
      }
      navigate(detailsPath, { replace: true, state: { exerciseUpdated: true } });
    } catch (requestError) {
      setError(requestError.message || "Unable to save this exercise.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className={styles.page}>
      <Header variant="blue">
        <h1 className={styles.headerTitle}>Edit Exercise</h1>
      </Header>

      <main className={styles.main}>
        {!form && !error && <p className={styles.loading}>Loading exercise…</p>}
        {!form && error && <p className={styles.loadError} role="alert">{error}</p>}

        {form && (
          <form className={styles.form} onSubmit={saveExercise}>
            <div className={styles.formHeading}>
              <div>
                <p className={styles.eyebrow}>Exercise settings</p>
                <h2>Edit {exerciseName}</h2>
              </div>
              <label className={styles.enabledControl}>
                <input
                  type="checkbox"
                  checked={form.enabled}
                  onChange={(event) => updateForm("enabled", event.target.checked)}
                />
                Active in sessions
              </label>
            </div>

            {error && <p className={styles.inlineError} role="alert">{error}</p>}

            <div className={styles.formGrid}>
              <section className={styles.card}>
                <h3>Exercise Mapping</h3>
                <label className={styles.field}>
                  <span>Exercise name</span>
                  <input
                    value={form.name}
                    onChange={(event) => updateForm("name", event.target.value)}
                    autoComplete="off"
                  />
                </label>
                <div className={styles.field}>
                  <span>Key binding</span>
                  <button
                    type="button"
                    className={styles.keyButton}
                    onClick={() => setDetectingKey(true)}
                    disabled={detectingKey}
                  >
                    {detectingKey
                      ? "Press any key…"
                      : form.keystroke
                        ? `Assigned: ${form.keystroke}`
                        : "Assign a key"}
                  </button>
                </div>
              </section>

              <section className={styles.card}>
                <h3>Sensitivity Thresholds</h3>
                <label className={styles.sliderField}>
                  <span>Joint angle tolerance: ±{form.toleranceDeg}°</span>
                  <input
                    type="range"
                    min="0"
                    max="45"
                    value={form.toleranceDeg}
                    onChange={(event) => updateForm("toleranceDeg", event.target.value)}
                  />
                </label>
                <label className={styles.sliderField}>
                  <span>Match ratio: {Math.round(form.minMatchRatio * 100)}%</span>
                  <input
                    type="range"
                    min="0.5"
                    max="1"
                    step="0.01"
                    value={form.minMatchRatio}
                    onChange={(event) => updateForm("minMatchRatio", event.target.value)}
                  />
                </label>
              </section>

              <section className={`${styles.card} ${styles.detectionCard}`}>
                <h3>Detection Area</h3>
                <p>Choose the joints used to recognise this exercise.</p>
                <label className={styles.fullBodyOption}>
                  <input
                    type="checkbox"
                    checked={form.selectedLandmarks === null}
                    onChange={(event) =>
                      updateForm("selectedLandmarks", event.target.checked ? null : [])
                    }
                  />
                  Full Body
                </label>
                <div className={styles.landmarkGroups}>
                  {Object.entries(groupedLandmarks).map(([group, items]) => (
                    <fieldset key={group} className={styles.landmarkGroup}>
                      <legend>{group.replaceAll("_", " ")}</legend>
                      {items.map((landmark) => (
                        <label key={landmark.id}>
                          <input
                            type="checkbox"
                            checked={
                              form.selectedLandmarks === null ||
                              form.selectedLandmarks.includes(landmark.id)
                            }
                            onChange={() => toggleLandmark(landmark.id)}
                          />
                          {landmark.label}
                        </label>
                      ))}
                    </fieldset>
                  ))}
                </div>
              </section>
            </div>

            <div className={styles.actions}>
              <button
                type="button"
                className={styles.cancelButton}
                onClick={() => navigate(detailsPath)}
              >
                Cancel
              </button>
              <button type="submit" className={styles.saveButton} disabled={saving}>
                {saving ? "Saving…" : "Save Changes"}
              </button>
            </div>
          </form>
        )}

        <button
          type="button"
          className={styles.backButton}
          onClick={() => navigate(detailsPath)}
          aria-label="Back to patient exercise details"
        >
          <img src={backIcon} alt="" />
        </button>
      </main>
    </div>
  );
}

export default EditPatientExercisePage;
