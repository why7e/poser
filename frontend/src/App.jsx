import { useCallback, useEffect, useState } from "react";
import {
  Routes,
  Route,
  Navigate,
  useSearchParams,
} from "react-router";
import WelcomePage from "./components/WelcomePage";
import AddNewExercisePage from "./components/AddNewExercisePage";
import CalibrationPage from "./components/CalibrationPage";
import LaunchSessionPage from "./components/LaunchSessionPage/LaunchSessionPage.jsx";
import EditExercisePage from "./components/EditExercisePage";
import DashboardPage from "./components/DashboardPage/DashboardPage.jsx";
import PatientExerciseDetailsPage from "./components/PatientExerciseDetailsPage.jsx";
import UserGuidePage from "./components/UserGuidePage/UserGuidePage.jsx";

const VIDEO_FULLSCREEN_EVENT =
  "human-controller:video-fullscreen-change";
const getDesktopApi = () => window.pywebview?.api;

function WindowOnTopButton() {
  const [isAvailable, setIsAvailable] = useState(false);
  const [isOnTop, setIsOnTop] = useState(false);
  const [isUpdating, setIsUpdating] = useState(false);
  const [isVideoFullScreen, setIsVideoFullScreen] = useState(false);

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
}

// Old /settings?pose=Name links -> /editExercise?exercise=Name
function LegacySettingsRedirect() {
  const [searchParams] = useSearchParams();
  const exerciseName =
    searchParams.get("exercise") || searchParams.get("pose");
  const target = exerciseName
    ? `/editExercise?exercise=${encodeURIComponent(exerciseName)}`
    : "/editExercise";
  return <Navigate to={target} replace />;
}

function App() {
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
}

export default App;
