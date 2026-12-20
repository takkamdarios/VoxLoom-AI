"use client";

import { AnimatePresence, motion, useReducedMotion } from "framer-motion";
import { useCallback, useEffect, useState } from "react";
import { SignalBeaconLogo } from "./SignalBeaconLogo";

const SEEN_KEY = "voxloom.splashSeen";

type Phase = "checking" | "show" | "done";

/**
 * Onboarding splash: plays the Signal Beacon animation on first load of a browser
 * session, then reveals the app. Click / Enter / Esc skips. Reduced-motion users get
 * a brief static mark.
 */
export function SplashGate({ children }: { children: React.ReactNode }) {
  const reduced = useReducedMotion();
  const [phase, setPhase] = useState<Phase>("checking");

  useEffect(() => {
    let seen = false;
    try {
      seen = window.sessionStorage.getItem(SEEN_KEY) === "1";
    } catch {
      /* ignore */
    }
    setPhase(seen ? "done" : "show");
  }, []);

  const finish = useCallback(() => {
    try {
      window.sessionStorage.setItem(SEEN_KEY, "1");
    } catch {
      /* ignore */
    }
    setPhase("done");
  }, []);

  useEffect(() => {
    if (phase !== "show") return;
    const t = window.setTimeout(finish, reduced ? 900 : 3000);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape" || e.key === "Enter" || e.key === " ") finish();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(t);
      window.removeEventListener("keydown", onKey);
    };
  }, [phase, reduced, finish]);

  return (
    <>
      {children}
      <AnimatePresence>
        {phase !== "done" && (
          <motion.div
            key="splash"
            className="vl-ambient fixed inset-0 z-[100] flex cursor-pointer items-center justify-center bg-bg"
            initial={{ opacity: 1 }}
            exit={{ opacity: 0, scale: 1.03 }}
            transition={{ duration: reduced ? 0.01 : 0.55, ease: "easeOut" }}
            onClick={finish}
            role="dialog"
            aria-label="VoxLoom AI is loading"
          >
            {phase === "show" && (
              <div className="flex flex-col items-center gap-8">
                <SignalBeaconLogo size={176} animated showWordmark layout="stacked" />
                <motion.p
                  className="text-xs tracking-[0.3em] text-muted uppercase"
                  initial={{ opacity: 0 }}
                  animate={{ opacity: 1 }}
                  transition={{ delay: reduced ? 0 : 1.9, duration: 0.6 }}
                >
                  Your AI social media operating system
                </motion.p>
              </div>
            )}
          </motion.div>
        )}
      </AnimatePresence>
    </>
  );
}
