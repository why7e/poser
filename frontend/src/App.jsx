import { BrowserRouter, Routes, Route } from "react-router-dom";
import WelcomePage from './components/WelcomePage';
import CalibrationPage from './components/CalibrationPage';

function App() {
  return (
      <Routes>
        <Route path="/" element={<WelcomePage />} />
        <Route path="/calibration" element={<CalibrationPage />} />
      </Routes>
  );
}

export default App;