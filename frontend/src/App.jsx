import { useCallback, useEffect, useState } from "react";
import {
  Routes,
  Route,
  Navigate,
  useSearchParams,
} from "react-router";
import WelcomePage from "./components/WelcomePage";
import AddNewExercisePage from "./components/ExercisePage/AddExercisePage/AddNewExercisePage.jsx";
import CalibrationPage from "./components/CalibrationPage";
import LaunchSessionPage from "./components/LaunchSessionPage/LaunchSessionPage.jsx";
import EditExercisePage from "./components/ExercisePage/EditExercisePage/EditExercisePage.jsx";
import DashboardPage from "./components/DashboardPage/DashboardPage.jsx";
import PatientExerciseDetailsPage from "./components/PatientExerciseDetailsPage.jsx";
import UserGuidePage from "./components/UserGuidePage/UserGuidePage.jsx";

// Custom DOM event dispatched elsewhere in the app when a <video> enters or
// exits fullscreen; used here to hide the "on top" button over fullscreen video
const VIDEO_FULLSCREEN_EVENT = "human-controller:video-fullscreen-change";
const getDesktopApi = () => window.pywebview?.api;

/**
 * WindowOnTopButton: toggles "always on top" for the desktop app window.
 * Renders nothing (and disables itself) when running outside the desktop
 * shell, since the pywebview API won't be present in a browser
 * Also hides itself while a video is fullscreen so it doesn't overlay it
 */
const WindowOnTopButton = () => {
  const [isAvailable, setIsAvailable] = useState(false);
  const [isOnTop, setIsOnTop] = useState(false);
  const [isUpdating, setIsUpdating] = useState(false);
  const [isVideoFullScreen, setIsVideoFullScreen] = useState(false);

  // Detect the desktop bridge and read its initial "on top" state. Runs
  // once on mount, and again whenever pywebview signals it's ready (the
  // bridge may not exist yet on the very first render)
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
      // Guards the async state updates above against firing after unmount
      isMounted = false;
      window.removeEventListener("pywebviewready", connectToDesktop);
    };
  }, []);

  // Track fullscreen video state so the button can hide itself
  useEffect(() => {
    const handleVideoFullscreenChange = (event) => {
      setIsVideoFullScreen(Boolean(event.detail));
    };

    window.addEventListener(
      VIDEO_FULLSCREEN_EVENT,
      handleVideoFullscreenChange,
    );

    return () => {
      window.removeEventListener(
        VIDEO_FULLSCREEN_EVENT,
        handleVideoFullscreenChange,
      );
    };
  }, []);

  /**
   * Flips the "always on top" state via the desktop bridge
   * Memoized so it stays referentially stable across renders
   */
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

  // Never overlay a fullscreen video with this button
  if (isVideoFullScreen) {
    return null;
  }

  const actionLabel = isOnTop
    ? "Stop keeping window on top"
    : "Keep window on top";

  return (
    <button
      type="button"
      className={`windowOnTopButton ${
        isOnTop ? "windowOnTopButtonActive" : ""
      }`}
      onClick={toggleWindowOnTop}
      aria-label={actionLabel}
      aria-pressed={isOnTop}
      title={
        isAvailable
          ? actionLabel
          : "Window on top is available in the desktop app"
      }
      disabled={!isAvailable || isUpdating}
    >
      <span className="windowOnTopIcon" aria-hidden="true" />
    </button>
  );
};

/**
 * LegacySettingsRedirect: preserves old bookmarks/links of the form
 * /settings?pose=Name (or ?exercise=Name) by redirecting them to the
 * current /editExercise?exercise=Name route
 */
const LegacySettingsRedirect = () => {
  const [searchParams] = useSearchParams();
  const exerciseName =
    searchParams.get("exercise") || searchParams.get("pose");
  const target = exerciseName
    ? `/editExercise?exercise=${encodeURIComponent(exerciseName)}`
    : "/editExercise";
  return <Navigate to={target} replace />;
};

/**
 * App: routes table plus the persistent "window on top" button that floats above 
 * every page
 */
const App = () => {
  return (
    <>
      <Routes>
        <Route path="/" element={<WelcomePage />} />
        <Route path="/addExercise" element={<AddNewExercisePage />} />
        <Route path="/calibration" element={<CalibrationPage />} />
        <Route path="/editExercise" element={<EditExercisePage />} />
        <Route path="/settings" element={<LegacySettingsRedirect />} />
        <Route path="/session" element={<LaunchSessionPage />} />
        <Route path="/dashboard" element={<DashboardPage />} />
        <Route path="/patient/:patientId" element={<PatientExerciseDetailsPage />} />
        <Route
          path="/patient/:patientId/exercises/new"
          element={<AddNewExercisePage />}
        />
        <Route path="/guide" element={<UserGuidePage />} />
      </Routes>
      <WindowOnTopButton />
    </>
  );
};

export default App;
