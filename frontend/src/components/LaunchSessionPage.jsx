import { useState, useEffect, useRef } from "react";
import { useNavigate } from "react-router-dom";
import { BACKEND_PORT } from "../constants.jsx";
import styles from "../styles/LaunchSessionPage.module.css";
import logo from "../assets/logo.png";
import activeIcon from "../assets/active-icon.png";
import inactiveIcon from "../assets/inactive-icon.png";

function LaunchSessionPage() {
  const navigate = useNavigate();

  const [started, setStarted] = useState(false);
  const [streamError, setStreamError] = useState(false);
  const [streamUrl, setStreamUrl] = useState(
    `http://localhost:${BACKEND_PORT}/video`
  );

  // List of exercises
  const [exercises, setExercises] = useState([]);
  
  // Name of matched pose if any 
  const [matchedPose, setMatchedPose] = useState(null);


  // const [isChecked, setIsChecked] = useState(false);
  // const handleCheckboxChange = (event) => {
  //   setIsChecked(event.target.checked);
  // };  

  return (
    <div className={styles.sessionPage}>
        <div className={styles.header}>
          <button className={styles.headerLeft} onClick={() => navigate("/")}>
            <img className={styles.headerImg} src={logo} alt="logo"/>
            <p className={styles.logoName}>
              Human Controller
            </p>
          </button>
        </div>

        <div className={styles.main}>
          {!started ? <h1>Ready to Launch</h1> : <h1>Session In Progress</h1>}
          <div className={styles.videoSection}>
            <div className={styles.videoHeader}>
              <h2>Camera Preview</h2>
              {!started ? 
                <div className={styles.statusBar} >
                  <p>Status: Inactive</p>
                  <img src={inactiveIcon} alt="red inactive dot"/>
                </div>
                : 
                <div className={styles.statusBar} >
                  <p>Status: Active</p>
                  <img src={activeIcon} alt="green inactive dot"/>
                </div>
              }
            </div>

            <div className={styles.videoStreamView}>
              
            </div>
          </div>

          <div className={styles.sideBar}>
            <div className={styles.exerciseList}>
              <h2>Active Exercises</h2>

              {/* scrollable cards for each of the saved exercises
                <div className={styles.exercise}>
                  <h3>{exercise name}</h3>
                  <p>{exercise key binding}</p>
                  <button>
                    goes to the edit exercise settings page for the particular exercise
                  </button>

                  <input
                    type="checkbox" 
                    checked={isChecked} 
                    onChange={handleCheckboxChange} 
                  />
                </div> 
              */}
            </div>
            
            {!started ? <button>Start Session</button> : <button>End Session</button>}
            
          </div>
          
        </div>
    </div>
  );
}

export default LaunchSessionPage;