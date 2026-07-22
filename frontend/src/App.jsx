import { BrowserRouter, Routes, Route } from "react-router-dom";
import WelcomePage from './components/WelcomePage';
import AddNewExercisePage from './components/AddNewExercisePage';
import CalibrationPage from './components/CalibrationPage';
import LaunchSessionPage from "./components/LaunchSessionPage";
// import SettingsPage from "./components/SettingsPage";

function App() {
  return (
      <Routes>
        <Route path="/" element={<WelcomePage />} />
        <Route path="/addExercise" element={<AddNewExercisePage />} />
        <Route path="/calibration" element={<CalibrationPage />} />
        {/* <Route path="/settings" element={<SettingsPage />} /> */}
        <Route path="/session" element={<LaunchSessionPage />} />
      </Routes>
  );
}

export default App;