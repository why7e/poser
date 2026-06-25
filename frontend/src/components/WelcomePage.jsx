import { Link } from "react-router-dom";

function WelcomePage() {
  return (
    <div>
        <h1>WELCOME PAGE HELLO</h1>
        <p>Start camera calibration here:</p>

        <Link className="primary-btn" to="/calibration">
          Start Calibration
        </Link>
    </div>
  );
}

export default WelcomePage;