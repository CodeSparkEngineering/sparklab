"use client";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { CheckCircle2, AlertTriangle, Box, Layers, Triangle, Maximize2, Droplets, Combine } from "lucide-react";
import type { MeshAnalysis, ChopParams } from "@/lib/api";

export function MeshStats({ stats, params }: { stats: MeshAnalysis | null; params: ChopParams }) {
  if (!stats) {
    return (
      <Card className="border-dashed">
        <CardContent className="flex flex-col items-center justify-center py-12 text-center text-zinc-400">
          <Box className="h-12 w-12 mb-3 opacity-30" />
          <div className="text-sm">Faça upload pra ver as estatísticas</div>
        </CardContent>
      </Card>
    );
  }

  const sx = stats.x * params.scale_factor;
  const sy = stats.y * params.scale_factor;
  const sz = stats.z * params.scale_factor;
  const fits = sx <= params.printer_x && sy <= params.printer_y && sz <= params.printer_z;

  return (
    <Card>
      <CardContent className="p-5 space-y-4">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2 min-w-0">
            <Box className="h-4 w-4 text-orange-500 shrink-0" />
            <div className="font-semibold text-sm truncate">{stats.filename}</div>
          </div>
          {fits ? (
            <Badge variant="success" className="gap-1">
              <CheckCircle2 className="h-3 w-3" /> Cabe
            </Badge>
          ) : (
            <Badge variant="warning" className="gap-1">
              <AlertTriangle className="h-3 w-3" /> Vai cortar
            </Badge>
          )}
        </div>

        <div className="grid grid-cols-2 gap-2">
          <Stat icon={<Maximize2 className="h-3.5 w-3.5" />} label="Dimensões" value={`${sx.toFixed(1)} × ${sy.toFixed(1)} × ${sz.toFixed(1)}`} unit="mm" />
          <Stat icon={<Triangle className="h-3.5 w-3.5" />} label="Faces" value={stats.faces.toLocaleString()} />
          <Stat icon={<Layers className="h-3.5 w-3.5" />} label="Vértices" value={stats.vertices.toLocaleString()} />
          <Stat icon={<Combine className="h-3.5 w-3.5" />} label="Corpos" value={stats.body_count.toString()} />
          {stats.volume_cm3 !== null && (
            <Stat icon={<Box className="h-3.5 w-3.5" />} label="Volume" value={stats.volume_cm3.toFixed(1)} unit="cm³" />
          )}
          <Stat
            icon={<Droplets className="h-3.5 w-3.5" />}
            label="Watertight"
            value={stats.watertight ? "Sim" : "Não"}
            valueClass={stats.watertight ? "text-emerald-600" : "text-amber-600"}
          />
        </div>
      </CardContent>
    </Card>
  );
}

function Stat({
  icon,
  label,
  value,
  unit,
  valueClass,
}: {
  icon: React.ReactNode;
  label: string;
  value: string;
  unit?: string;
  valueClass?: string;
}) {
  return (
    <div className="rounded-lg bg-gradient-to-br from-zinc-50 to-orange-50/40 border border-zinc-200/60 px-3 py-2 dark:from-zinc-900 dark:to-orange-950/20 dark:border-zinc-800/60">
      <div className="flex items-center gap-1.5 text-[10px] font-semibold uppercase tracking-wider text-zinc-500">
        {icon}
        {label}
      </div>
      <div className={`mt-0.5 font-mono text-sm font-bold ${valueClass || "text-zinc-900 dark:text-zinc-100"}`}>
        {value}{unit && <span className="ml-1 text-xs font-normal text-zinc-500">{unit}</span>}
      </div>
    </div>
  );
}
