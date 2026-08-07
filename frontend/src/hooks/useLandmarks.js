import { useEffect, useState } from "react";
import { fetchLandmarks } from "../components/ExercisePage/EditExercisePage/exerciseApi.js";

/**
 * useLandmarks: loads the list of trackable joints/landmarks once, on mount
 * @returns {Array<{id: number, label: string, group: string}>}
 */
export const useLandmarks = () => {
  const [landmarks, setLandmarks] = useState([]);

  useEffect(() => {
    let isMounted = true;

    const load = async () => {
      try {
        const data = await fetchLandmarks();
        if (isMounted) setLandmarks(data);
      } catch (error) {
        console.error("Failed to load landmarks:", error);
      }
    };

    load();
    return () => {
      isMounted = false;
    };
  }, []);

  return landmarks;
};
