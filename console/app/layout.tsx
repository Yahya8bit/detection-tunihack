import "@fontsource-variable/inter";
import "./globals.css";
import Link from "next/link";
import type { Metadata } from "next";
import Nav from "@/components/Nav";
import VideoMode from "@/components/VideoMode";

export const metadata: Metadata = { title: "Tunance console", description: "Demo console: assess, replay, metrics" };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-screen">
        <VideoMode />
        <header className="border-b border-line">
          <div className="mx-auto flex max-w-7xl items-center justify-between px-6 py-4">
            <Link href="/assess" className="flex items-center gap-2 text-lg font-semibold text-white">
              <span className="inline-block h-3 w-3 rounded-sm bg-teal" /> Tunance <span className="text-sm font-normal text-slate-500">console</span>
            </Link>
            <Nav />
          </div>
        </header>
        <main className="mx-auto max-w-7xl px-6 py-8">{children}</main>
      </body>
    </html>
  );
}
