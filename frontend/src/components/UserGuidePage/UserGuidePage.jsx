import { useEffect, useState } from "react";
import { useNavigate, useSearchParams } from "react-router";
import Header from "../Header";
import Sidebar from "./Sidebar";
import { guideSection } from "../../data/guideSection.js";
import styles from "../../styles/UserGuidePage.module.css";
import leftArrowIcn from "../../assets/left-arrow.png";
import rightArrowIcn from "../../assets/right-arrow.png";
import backBtn from "../../assets/back-icon.png";

function UserGuidePage() {
  const navigate = useNavigate();
  const [searchParams, setSearchParams] = useSearchParams();
  const activeId = searchParams.get("section") || "add-patient-record";
  const ActiveSection = guideSection[activeId];
  const [showSidebar, setShowSidebar] = useState(true);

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
      <div className={styles.secondaryContent}></div>
      <div
        className={`${styles.main} ${!showSidebar ? styles.mainCentered : ""}`}
      >
        {showSidebar && (
          <Sidebar
            activeId={activeId}
            onSelect={(id) => setSearchParams({ section: id })}
          />
        )}
        <div className={styles.contentArea}>
          {ActiveSection ? (
            <ActiveSection
              onNavigate={(id) => setSearchParams({ section: id })}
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
          alt="back to welcome page"
          onClick={() => navigate(-1)}
        />
      </div>
    </div>
  );
}

export default UserGuidePage;
