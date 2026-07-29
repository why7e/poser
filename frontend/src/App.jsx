import { Routes, Route, Navigate, useSearchParams } from "react-router-dom";
import WelcomePage from './components/WelcomePage';
import AddNewExercisePage from './components/AddNewExercisePage';
import CalibrationPage from './components/CalibrationPage';
import LaunchSessionPage from "./components/LaunchSessionPage";
import EditExercisePage from "./components/EditExercisePage";
import DashboardPage from "./components/DashboardPage/DashboardPage.jsx";
import PatientExerciseDetailsPage from "./components/PatientExerciseDetailsPage.jsx";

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
      </Routes>
  );
}

export default App;
