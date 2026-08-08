import { useEffect, useState } from "react";
import { toPynputKey } from "../utils/pynputKey.js";

/**
 * Manages "click a button, then press a key" capture for a key-binding
 * field, resolving the pressed key to a pynput-compatible name.
 * @param {{ onCapture: (pynputKey: string) => void, onUnsupported?: (rawKey: string) => void }} handlers
 * @returns {{ detecting: boolean, startDetecting: () => void }}
 */
export const useKeyCapture = ({ onCapture, onUnsupported }) => {
  const [detecting, setDetecting] = useState(false);

  useEffect(() => {
    if (!detecting) return;

    const handleKeyDown = (event) => {
      // Ignore keystrokes typed into text inputs (e.g. the name field).
      if (event.target.tagName === "INPUT") return;

      const pynputKey = toPynputKey(event);
      if (!pynputKey) {
        onUnsupported?.(event.key);
        return;
      }

      onCapture(pynputKey);
      setDetecting(false);
    };

    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [detecting, onCapture, onUnsupported]);

  return { detecting, startDetecting: () => setDetecting(true) };
};
