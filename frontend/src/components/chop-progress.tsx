"use client";
import { Loader2, CheckCircle2, AlertCircle, Sparkles } from "lucide-react";
import { Progress } from "@/components/ui/progress";
import { Card, CardContent } from "@/components/ui/card";
import type { JobEvent } from "@/lib/api";
import { cn } from "@/lib/utils";

const STAGES = [
  { id: "preparing", label: "Preparando", emoji: "🔧" },
  { id: "loading", label: "Lendo malha", emoji: "📂" },
  { id: "searching", label: "Buscando árvore BSP", emoji: "🔍" },
  { id: "connectors", label: "Posicionando conectores", emoji: "🔗" },
  { id: "exporting", label: "Exportando peças", emoji: "💾" },
  { id: "done", label: "Concluído", emoji: "✅" },
];

export function ChopProgress({
  events,
  status,
}: {
  events: JobEvent[];
  status: "idle" | "running" | "completed" | "failed";
}) {
  const last = events[events.length - 1];
  const progress = (last?.progress || 0) * 100;
  const currentStage = last?.stage || "preparing";
  const reachedIdx = STAGES.findIndex((s) => s.id === currentStage);

  return (
    <Card className="overflow-hidden">
      <div className="absolute inset-x-0 top-0 h-1 bg-gradient-to-r from-orange-500 via-amber-500 to-zinc-500" />
      <CardContent className="p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            {status === "running" && <Loader2 className="h-5 w-5 animate-spin text-orange-500" />}
            {status === "completed" && <CheckCircle2 className="h-5 w-5 text-emerald-500" />}
            {status === "failed" && <AlertCircle className="h-5 w-5 text-red-500" />}
            {status === "idle" && <Sparkles className="h-5 w-5 text-orange-400" />}
            <div className="font-semibold">
              {status === "running" && (last?.message || "Processando…")}
              {status === "completed" && "Corte concluído"}
              {status === "failed" && "Falha no processamento"}
              {status === "idle" && "Aguardando início"}
            </div>
          </div>
          <div className="text-sm font-mono font-semibold text-orange-600 dark:text-orange-400">
            {progress.toFixed(0)}%
          </div>
        </div>

        <Progress value={progress} />

        <div className="flex items-center justify-between gap-2 pt-1">
          {STAGES.map((s, i) => {
            const reached = i <= reachedIdx;
            const active = i === reachedIdx && status === "running";
            return (
              <div key={s.id} className="flex flex-col items-center gap-1 flex-1 min-w-0">
                <div
                  className={cn(
                    "flex h-8 w-8 items-center justify-center rounded-full text-sm transition-all",
                    reached
                      ? "bg-gradient-to-br from-orange-500 to-amber-500 text-white shadow-md"
                      : "bg-zinc-100 text-zinc-400 dark:bg-zinc-800",
                    active && "animate-glow",
                  )}
                >
                  {reached && i === STAGES.length - 1 ? (
                    <CheckCircle2 className="h-4 w-4" />
                  ) : (
                    <span>{s.emoji}</span>
                  )}
                </div>
                <div
                  className={cn(
                    "text-[10px] font-medium text-center leading-tight truncate w-full",
                    reached ? "text-zinc-700 dark:text-zinc-300" : "text-zinc-400",
                  )}
                >
                  {s.label}
                </div>
              </div>
            );
          })}
        </div>
      </CardContent>
    </Card>
  );
}
