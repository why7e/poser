import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import Header from "../Header";
import Sidebar from "./Sidebar";
import { guideSection } from "../../data/guideSection.js";
import styles from "../../styles/UserGuidePage.module.css";
import leftArrowIcn from "../../public/left-arrow.png";
import rightArrowIcn from "../../public/right-arrow.png";
import backBtn from "../../public/back-icon.png";

/**
 * UserGuidePage: walkthrough guide for clinicians, made up of navigatable
 * sections (see data/guideSection.js)
 * The active section is driven by the `section` query param, so guide pages are
 * linkable and the back and page related buttons work as expected
 */
function UserGuidePage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeId = searchParams.get("section") || "add-patient-record";
  const ActiveSection = guideSection[activeId];
  const [showSidebar, setShowSidebar] = useState(true);

  // Scroll to the top of page whenever the active section changes, so switching
  // sections doesn't leave the reader mid-scroll from the previous section
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [activeId]);

  return (
    <div className={styles.userGuidePage}>
      <Header />
      <div className={styles.primaryContent}>
        <div className={styles.primaryContentLeft}>
          {/* Navigates back to dashboard page so clincian can start rehab sessions */}
          <button
            data-testid="backToHomeButton"
            className={styles.navBtn}
            onClick={() => navigate("/")}
          >
            <img className={styles.arrowIcn} src={leftArrowIcn} alt="" />
            Back to Home
          </button>
          {/* User can toggle button to show or hide sidebar */}
          <button
            data-testid="sidebarToggleButton"
            className={styles.sidebarToggleBtn}
            onClick={() => setShowSidebar((prev) => !prev)}
          >
            {showSidebar ? "Hide Sidebar" : "Show Sidebar"}
          </button>
        </div>
        <div className={styles.primaryContentRight}>
          {/* Navigates back to dashboard page so clincian can start rehab sessions */}
          <button
            data-testid="goToDashboardButton"
            className={styles.navBtn}
            onClick={() => navigate("/dashboard")}
          >
            Go to Dashboard
            <img className={styles.arrowIcn} src={rightArrowIcn} alt="" />
          </button>
        </div>
      </div>

      {/* Side bar to navigate around user guide sections when clicked on */}
      <div className={`${styles.main} ${!showSidebar ? styles.mainCentered : ""}`}>
        {showSidebar && (
          <Sidebar
            activeId={activeId}
            // change active session when a section is selected and replace with most recent entry
            onSelect={(id) => setSearchParams({ section: id }, { replace: true })}
          />
        )}
        <div className={styles.contentArea}>
          {ActiveSection ? (
            <ActiveSection
              onNavigate={(id) => setSearchParams({ section: id }, { replace: true })}
            />
          ) : (
            <p>Section not found.</p>
          )}
        </div>
      </div>
      <div className={styles.guideFooter}>
        <img
          data-testid="userGuideBackButton"
          className={styles.backBtn}
          src={backBtn}
          alt="back to previous page"
          onClick={() => navigate(-1)}
        />
      </div>
    </div>
  );
}

export default UserGuidePage;
