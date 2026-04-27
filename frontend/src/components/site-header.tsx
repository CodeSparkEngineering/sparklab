"use client";
import Link from "next/link";
import { useEffect, useState } from "react";
import { Sparkles, History, Info, MessageSquare } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Logo } from "@/components/ui/logo";
import { fetchHealth } from "@/lib/api";

export function SiteHeader() {
  const [aiOn, setAiOn] = useState<boolean | null>(null);

  useEffect(() => {
    fetchHealth()
      .then((d) => setAiOn(d.ai_available))
      .catch(() => setAiOn(false));
  }, []);

  return (
    <header className="sticky top-0 z-40 border-b border-zinc-200/40 bg-white/70 backdrop-blur-xl dark:border-zinc-800/40 dark:bg-zinc-950/70">
      <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-4 py-3 md:px-8">
        <Link href="/" className="flex items-center gap-2">
          <Logo className="h-10 w-10 rounded-lg shadow-md shadow-orange-900/10" />
          <div className="flex flex-col leading-none">
            <span className="text-base font-bold tracking-tight">SparkLab</span>
            <span className="text-[10px] font-medium uppercase tracking-wider text-zinc-500">
              3D · powered by AI
            </span>
          </div>
        </Link>

        <nav className="hidden items-center gap-1 md:flex">
          <NavLink href="/" icon={<Sparkles className="h-4 w-4" />}>Cortar</NavLink>
          <NavLink href="/history" icon={<History className="h-4 w-4" />}>Histórico</NavLink>
          <NavLink href="/about" icon={<Info className="h-4 w-4" />}>Sobre</NavLink>
        </nav>

        <div className="flex items-center gap-2">
          {aiOn === null ? (
            <Badge variant="secondary" className="gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-zinc-400 animate-pulse" />
              <span className="hidden sm:inline">Conectando…</span>
            </Badge>
          ) : aiOn ? (
            <Badge variant="success" className="gap-1.5">
              <MessageSquare className="h-3 w-3" />
              <span className="hidden sm:inline">IA Gemini</span>
            </Badge>
          ) : (
            <Badge variant="warning" className="gap-1.5">
              <span className="h-1.5 w-1.5 rounded-full bg-amber-500" />
              <span className="hidden sm:inline">IA off</span>
            </Badge>
          )}
        </div>
      </div>
    </header>
  );
}

function NavLink({ href, icon, children }: { href: string; icon: React.ReactNode; children: React.ReactNode }) {
  return (
    <Link
      href={href}
      className="flex items-center gap-1.5 rounded-lg px-3 py-2 text-sm font-medium text-zinc-700 transition-colors hover:bg-orange-50 hover:text-orange-700 dark:text-zinc-300 dark:hover:bg-orange-950/40 dark:hover:text-orange-300"
    >
      {icon}
      {children}
    </Link>
  );
}
