import type { Metadata } from "next";
import "@fontsource-variable/inter";
import "@fontsource/cal-sans/400.css";
import "./globals.css";

// Runs before paint: saved choice, else the OS preference.
const THEME_JS = `(function(){try{var t=localStorage.getItem("theme");if(t!=="light"&&t!=="dark")t=matchMedia("(prefers-color-scheme: light)").matches?"light":"dark";document.documentElement.dataset.theme=t}catch(e){}})()`;

const base = process.env.NEXT_PUBLIC_BASE ?? "";
export const metadata: Metadata = {
  title: "Tunance: a guardrail for financial AI agents",
  description: "Tunance verifies every payment an AI agent proposes before money moves, with an explainable ALLOW / REVIEW / BLOCK verdict and a signed token the payment gateway must verify.",
  icons: { icon: `${base}/favicon.svg` },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning>
      <head><script dangerouslySetInnerHTML={{ __html: THEME_JS }} /></head>
      <body>{children}</body>
    </html>
  );
}
