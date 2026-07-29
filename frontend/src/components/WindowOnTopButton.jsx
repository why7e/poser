import { useCallback, useEffect, useState } from "react";
import styles from "../styles/WindowOnTopButton.module.css";

const getDesktopApi = () => window.pywebview?.api;

function WindowOnTopButton() {
  const [isAvailable, setIsAvailable] = useState(false);
  const [isOnTop, setIsOnTop] = useState(false);
  const [isUpdating, setIsUpdating] = useState(false);

  useEffect(() => {
    let isMounted = true;

    const connectToDesktop = async () => {
      const api = getDesktopApi();

      if (!api?.set_window_on_top || !api?.get_window_on_top) {
        return;
      }

      setIsAvailable(true);

      try {
        const currentState = await api.get_window_on_top();
        if (isMounted) {
          setIsOnTop(Boolean(currentState));
        }
      } catch (error) {
        console.error("Could not read the window-on-top state.", error);
      }
    };

    connectToDesktop();
    window.addEventListener("pywebviewready", connectToDesktop);

    return () => {
      isMounted = false;
      window.removeEventListener("pywebviewready", connectToDesktop);
    };
  }, []);

  const toggleWindowOnTop = useCallback(async () => {
    const api = getDesktopApi();

    if (!api?.set_window_on_top || isUpdating) {
      return;
    }

    setIsUpdating(true);

    try {
      const nextState = await api.set_window_on_top(!isOnTop);
      setIsOnTop(Boolean(nextState));
    } catch (error) {
      console.error("Could not change the window-on-top state.", error);
    } finally {
      setIsUpdating(false);
    }
  }, [isOnTop, isUpdating]);

  const actionLabel = isOnTop
    ? "Stop keeping window on top"
    : "Keep window on top";
  const title = isAvailable
    ? actionLabel
    : "Window on top is available in the desktop app";

  return (
    <button
      type="button"
      className={`${styles.button} ${isOnTop ? styles.active : ""}`}
      onClick={toggleWindowOnTop}
      aria-label={actionLabel}
      aria-pressed={isOnTop}
      title={title}
      disabled={!isAvailable || isUpdating}
    >
      <span className={styles.icon} aria-hidden="true" />
    </button>
  );
}

export default WindowOnTopButton;
