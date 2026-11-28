import type { Metadata } from "next";
import "./globals.css";

const base = process.env.NEXT_PUBLIC_BASE ?? "";
export const metadata: Metadata = {
  title: "Tunance: a security layer for financial AI agents",
  description: "Tunance verifies every payment an AI agent proposes before money moves, with an explainable ALLOW / REVIEW / BLOCK verdict and a signed token the payment gateway must verify.",
  icons: { icon: `${base}/logo.png` },
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
