import { BrowserRouter, Routes, Route } from "react-router-dom";
import WelcomePage from './components/WelcomePage';
import AddNewExercisePage from './components/AddNewExercisePage';
import CalibrationPage from './components/CalibrationPage';
import LaunchSessionPage from "./components/LaunchSessionPage";
// import SettingsPage from "./components/SettingsPage";
import DashboardPage from "./components/DashboardPage/DashboardPage.jsx";

function App() {
  return (
      <Routes>
        <Route path="/" element={<WelcomePage />} />
        <Route path="/addExercise" element={<AddNewExercisePage />} />
        <Route path="/calibration" element={<CalibrationPage />} />
        {/* <Route path="/settings" element={<SettingsPage />} /> */}
        <Route path="/session" element={<LaunchSessionPage />} />
        <Route path="/dashboard" element={<DashboardPage />} />
      </Routes>
  );
}

export default App;