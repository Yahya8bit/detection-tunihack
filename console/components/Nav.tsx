"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";

const items = [["/assess", "Assess"], ["/replay", "Replay"], ["/metrics", "Metrics"]];
export default function Nav() {
  const p = usePathname();
  return (
    <nav className="flex gap-1">
      {items.map(([href, label]) => (
        <Link key={href} href={href}
          className={`rounded-lg px-4 py-1.5 text-sm font-medium ${p.startsWith(href) ? "bg-card text-teal" : "text-slate-400 hover:text-white"}`}>
          {label}
        </Link>
      ))}
    </nav>
  );
}
