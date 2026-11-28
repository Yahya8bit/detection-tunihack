import type { Metadata } from "next";
import "./globals.css";

export const metadata: Metadata = {
  title: "Tunance: a security layer for financial AI agents",
  description: "Tunance inspects every operation an AI agent proposes and returns an explainable ALLOW / REVIEW / BLOCK verdict with a signed token the payment gateway must verify.",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
