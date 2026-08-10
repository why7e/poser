import styles from "../../styles/EditExercisePage.module.css";

/**
 * One labeled range slider with a fill bar and min/current/max ticks.
 * @param {{ label: string, value: number, min: number, max: number, step?: number,
 *   fill: string, onChange: (value: number) => void, disabled: boolean, 
 *   formatTick: (value: number) => string 
 * }} props
 */
const SliderGroup = ({
  testId,
  label,
  value,
  min,
  max,
  step,
  fill,
  onChange,
  disabled,
  formatTick,
}) => (
  <div className={styles.sliderGroup}>
    <p className={styles.sliderLabel}>{label}</p>
    <input
      data-testid={testId}
      className={styles.slider}
      type="range"
      min={min}
      max={max}
      step={step}
      value={value}
      onChange={(event) => onChange(Number(event.target.value))}
      disabled={disabled}
      style={{ "--fill": fill }}
    />
    <div className={styles.sliderTicks}>
      <span>{formatTick(min)}</span>
      <span>{formatTick(value)}</span>
      <span>{formatTick(max)}</span>
    </div>
  </div>
);

/**
 * The three sensitivity sliders: joint angle tolerance, match ratio, and
 * hold duration. Fill percentages are computed by the caller so this stays
 * a plain rendering component.
 * @param {{
 *   toleranceDeg: number, onToleranceChange: (value: number) => void,
 *   minMatchRatio: number, onMinMatchRatioChange: (value: number) => void,
 *   holdDurationSeconds: number, onHoldDurationChange: (value: number) => void,
 *   disabled: boolean,
 * }} props
 */
const SensitivitySliders = ({
  toleranceDeg,
  onToleranceChange,
  minMatchRatio,
  onMinMatchRatioChange,
  holdDurationSeconds,
  onHoldDurationChange,
  disabled,
}) => {
  const toleranceFill = `${(toleranceDeg / 45) * 100}%`;
  const ratioFill = `${((minMatchRatio - 0.5) / 0.5) * 100}%`;
  const holdDurationFill = `${(holdDurationSeconds / 10) * 100}%`;

  return (
    <section className={styles.box}>
      <h2 className={styles.boxTitle}>Sensitivity Thresholds</h2>
      {/* Three sliders for joint angle, match ratio and hold duration */}
      <div className={styles.sensitivitySliders}>
        <SliderGroup
          testId="jointAngleToleranceSlider"
          label="Joint Angle Tolerance Ranges"
          value={toleranceDeg}
          min={0}
          max={45}
          fill={toleranceFill}
          onChange={onToleranceChange}
          disabled={disabled}
          formatTick={(value) => `±${value}°`}
        />
        <SliderGroup
          testId="minMatchRatioSlider"
          label="Match Ratio"
          value={minMatchRatio}
          min={0.5}
          max={1}
          step={0.01}
          fill={ratioFill}
          onChange={onMinMatchRatioChange}
          disabled={disabled}
          formatTick={(value) => `${Math.round(value * 100)}%`}
        />
        <SliderGroup
          testId="holdDurationSlider"
          label="Hold Duration"
          value={holdDurationSeconds}
          min={0}
          max={10}
          step={0.5}
          fill={holdDurationFill}
          onChange={onHoldDurationChange}
          disabled={disabled}
          formatTick={(value) => `${value}s`}
        />
      </div>
    </section>
  );
};

export default SensitivitySliders;
