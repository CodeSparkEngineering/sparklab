"use client";
import { useState } from "react";
import { Card, CardContent } from "@/components/ui/card";
import { Button } from "@/components/ui/button";
import { Badge } from "@/components/ui/badge";
import { Download, Eye, Package2, Link2, Cog } from "lucide-react";
import { StlViewer } from "./stl-viewer";
import { jobFileUrl, type JobResult } from "@/lib/api";

const PART_COLORS = [
  "#8b5cf6", "#ec4899", "#06b6d4", "#10b981",
  "#f59e0b", "#ef4444", "#6366f1", "#14b8a6",
];

export function ResultGrid({ result }: { result: JobResult }) {
  const [selectedIdx, setSelectedIdx] = useState(0);
  const selectedPart = result.parts[selectedIdx];
  const selectedUrl = selectedPart ? jobFileUrl(result.job_dir, selectedPart) : null;
  const zipUrl = result.has_zip !== false ? jobFileUrl(result.job_dir, "all_parts.zip") : null;

  return (
    <Card className="overflow-hidden">
      <CardContent className="p-5 space-y-4">
        <div className="flex items-center justify-between flex-wrap gap-2">
          <div className="flex items-center gap-2">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-emerald-400 to-teal-500 text-white shadow-md">
              <Package2 className="h-5 w-5" />
            </div>
            <div>
              <div className="font-semibold">Resultado do corte</div>
              <div className="text-xs text-zinc-500">{result.source}</div>
            </div>
          </div>
          <div className="flex items-center gap-1.5">
            <Badge variant="success" className="gap-1">
              <Package2 className="h-3 w-3" />
              {result.n_parts} peças
            </Badge>
            <Badge variant="default" className="gap-1">
              <Link2 className="h-3 w-3" />
              {result.n_connectors} conectores
            </Badge>
          </div>
        </div>

        <StlViewer
          url={selectedUrl}
          color={PART_COLORS[selectedIdx % PART_COLORS.length]}
          height={360}
        />

        <div className="grid grid-cols-2 sm:grid-cols-3 md:grid-cols-4 gap-2">
          {result.parts.map((p, i) => (
            <button
              key={p}
              onClick={() => setSelectedIdx(i)}
              className={`relative rounded-xl border-2 px-3 py-2 text-left transition-all ${
                i === selectedIdx
                  ? "border-orange-500 bg-orange-50 dark:bg-orange-950/40 shadow-md shadow-orange-500/20"
                  : "border-zinc-200 hover:border-orange-300 dark:border-zinc-800 dark:hover:border-orange-700"
              }`}
            >
              <div className="flex items-center gap-1.5">
                <div
                  className="h-2.5 w-2.5 rounded-full"
                  style={{ background: PART_COLORS[i % PART_COLORS.length] }}
                />
                <div className="text-xs font-mono font-semibold truncate">{p}</div>
              </div>
              {i === selectedIdx && (
                <Eye className="absolute right-2 top-2 h-3 w-3 text-orange-500" />
              )}
            </button>
          ))}
        </div>

        <div className="flex flex-wrap gap-2 pt-2">
          {zipUrl && (
            <Button asChild>
              <a href={zipUrl} download>
                <Download className="h-4 w-4" />
                Baixar todas (.zip)
              </a>
            </Button>
          )}
          {selectedUrl && (
            <Button variant="outline" asChild>
              <a href={selectedUrl} download>
                <Download className="h-4 w-4" />
                Baixar peça atual
              </a>
            </Button>
          )}
        </div>

        <details className="mt-2 text-xs">
          <summary className="cursor-pointer text-zinc-500 flex items-center gap-1.5">
            <Cog className="h-3 w-3" />
            Parâmetros usados
          </summary>
          <div className="mt-2 grid grid-cols-2 gap-x-4 gap-y-1 font-mono text-[11px] text-zinc-600 dark:text-zinc-400">
            <div>impressora: {result.printer.join(" × ")} mm</div>
            <div>diâmetro: {result.connector_diameter} mm</div>
            <div>espaçamento: {result.connector_spacing} mm</div>
            <div>tolerância: {result.connector_tolerance} mm</div>
            <div>escala: {result.scale_factor}×</div>
            <div>beam: {result.beam_width}</div>
          </div>
        </details>
      </CardContent>
    </Card>
  );
}
