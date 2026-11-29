"use client";
import { Suspense, useEffect } from "react";
import { useSearchParams } from "next/navigation";

// ?video=1 turns on recording mode (larger type, no dev overlay); ?video=0 turns it off. Kept for the tab's session.
function Inner() {
  const sp = useSearchParams(), v = sp.get("video");
  useEffect(() => {
    try { if (v === "1") sessionStorage.setItem("video", "1"); if (v === "0") sessionStorage.removeItem("video"); } catch {}
    let on = v === "1";
    try { on = v === "0" ? false : on || sessionStorage.getItem("video") === "1"; } catch {}
    document.documentElement.dataset.video = on ? "1" : "0";
  }, [v]);
  return null;
}
export default function VideoMode() { return <Suspense><Inner /></Suspense>; }
