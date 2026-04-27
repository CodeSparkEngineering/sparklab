"use client";
import { useState } from "react";
import { Sparkles, Scissors, Loader2 } from "lucide-react";
import { Logo } from "@/components/ui/logo";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Dropzone } from "@/components/dropzone";
import { ParamsPanel } from "@/components/params-panel";
import { MeshStats } from "@/components/mesh-stats";
import { StlViewer } from "@/components/stl-viewer";
import { ChopProgress } from "@/components/chop-progress";
import { ResultGrid } from "@/components/result-grid";
import { AIChatButton } from "@/components/ai-chat";
import { useApp } from "@/lib/store";
import { analyzeMesh, startChop, streamChop, uploadFileUrl, type JobEvent, type JobResult } from "@/lib/api";
import { toast } from "sonner";

export default function HomePage() {
  const { file, meshStats, params, setFile, setMeshStats } = useApp();
  const [analyzing, setAnalyzing] = useState(false);
  const [events, setEvents] = useState<JobEvent[]>([]);
  const [status, setStatus] = useState<"idle" | "running" | "completed" | "failed">("idle");
  const [result, setResult] = useState<JobResult | null>(null);
  const [error, setError] = useState<string | null>(null);

  const onFile = async (f: File) => {
    setFile(f);
    setMeshStats(null);
    setResult(null);
    setStatus("idle");
    setEvents([]);
    setAnalyzing(true);
    try {
      const stats = await analyzeMesh(f);
      setMeshStats(stats);
    } catch (e) {
      toast.error("Falha na análise", { description: (e as Error).message });
    } finally {
      setAnalyzing(false);
    }
  };

  const onChop = async () => {
    if (!file) return;
    setStatus("running");
    setEvents([]);
    setResult(null);
    setError(null);
    try {
      const { job_id } = await startChop(file, params);
      streamChop(
        job_id,
        (e) => setEvents((cur) => [...cur, e]),
        (res, err) => {
          if (err) {
            setStatus("failed");
            setError(err);
            toast.error("Corte falhou", { description: err });
          } else {
            setStatus("completed");
            setResult(res);
            toast.success("Corte concluído!", {
              description: `${res?.n_parts} peças, ${res?.n_connectors} conectores`,
            });
          }
        },
      );
    } catch (e) {
      setStatus("failed");
      setError((e as Error).message);
      toast.error("Erro ao iniciar", { description: (e as Error).message });
    }
  };

  const previewUrl =
    meshStats ? uploadFileUrl(meshStats.upload_id, meshStats.filename) : null;

  return (
    <div className="mx-auto max-w-7xl px-4 py-6 md:px-8 md:py-10">
      <Hero />

      <div className="mt-8 grid grid-cols-1 lg:grid-cols-12 gap-6">
        <div className="lg:col-span-5 space-y-4">
          <Dropzone onFile={onFile} filename={file?.name} />

          <Card>
            <CardContent className="p-0">
              <StlViewer
                url={previewUrl}
                color="#8b5cf6"
                height={300}
                className="!rounded-none !border-0"
              />
            </CardContent>
          </Card>

          {analyzing ? (
            <Card>
              <CardContent className="flex items-center justify-center gap-2 py-6 text-zinc-500">
                <Loader2 className="h-4 w-4 animate-spin" />
                Analisando malha…
              </CardContent>
            </Card>
          ) : (
            <MeshStats stats={meshStats} params={params} />
          )}

          <ParamsPanel />

          <Button
            onClick={onChop}
            disabled={!file || status === "running"}
            size="lg"
            className="w-full"
          >
            {status === "running" ? (
              <>
                <Loader2 className="h-5 w-5 animate-spin" />
                Cortando…
              </>
            ) : (
              <>
                <Scissors className="h-5 w-5" />
                Cortar modelo
              </>
            )}
          </Button>
        </div>

        <div className="lg:col-span-7 space-y-4">
          {status === "idle" && !result && <EmptyState />}

          {(status === "running" || status === "completed" || status === "failed") && (
            <ChopProgress events={events} status={status} />
          )}

          {error && (
            <Card className="border-red-200 bg-red-50/50 dark:border-red-900 dark:bg-red-950/20">
              <CardContent className="p-4">
                <div className="text-sm font-semibold text-red-900 dark:text-red-200">Erro</div>
                <div className="mt-1 text-xs font-mono text-red-700 dark:text-red-300">{error}</div>
              </CardContent>
            </Card>
          )}

          {result && <ResultGrid result={result} />}
        </div>
      </div>

      <AIChatButton />
    </div>
  );
}

function Hero() {
  return (
    <div className="relative overflow-hidden rounded-3xl gradient-bg p-8 md:p-12 text-white shadow-2xl shadow-orange-500/20">
      <div className="absolute -top-1/2 -right-1/4 h-[500px] w-[500px] rounded-full bg-white/10 blur-3xl pointer-events-none" />
      <div className="absolute -bottom-1/4 -left-1/4 h-[400px] w-[400px] rounded-full bg-zinc-300/20 blur-3xl pointer-events-none" />
      <div className="relative">
        <Logo className="mb-6 h-16 w-16 rounded-xl shadow-xl shadow-orange-900/30" />
        <Badge variant="outline" className="border-white/40 bg-white/10 text-white mb-4">
          <Sparkles className="h-3 w-3 mr-1" />
          IA Gemini integrada
        </Badge>
        <h1 className="text-3xl md:text-5xl font-bold tracking-tight max-w-2xl">
          Particione modelos 3D em peças imprimíveis
        </h1>
        <p className="mt-3 text-base md:text-lg text-white/90 max-w-xl">
          Algoritmo Matusik Chopper + auto-encaixes + assistente Gemini que ajusta os parâmetros pra você.
        </p>
        <div className="mt-6 flex flex-wrap gap-2">
          {["⚡ Beam search", "🔗 Auto conectores", "🖨️ Bambu Lab", "🧠 Gemini 2.5"].map((b) => (
            <span
              key={b}
              className="rounded-full border border-white/30 bg-white/10 px-3 py-1 text-xs font-medium backdrop-blur-sm"
            >
              {b}
            </span>
          ))}
        </div>
      </div>
    </div>
  );
}

function EmptyState() {
  return (
    <Card className="border-dashed">
      <CardContent className="flex flex-col items-center justify-center py-16 text-center space-y-4">
        <Logo className="h-20 w-20 rounded-2xl shadow-xl shadow-orange-900/10 animate-float" />
        <div>
          <div className="text-lg font-semibold">Pronto pra cortar</div>
          <p className="text-sm text-zinc-500 mt-1 max-w-sm">
            Faça upload de um STL, ajuste os parâmetros (ou peça pra IA) e clique em <b>Cortar modelo</b>
          </p>
        </div>
      </CardContent>
    </Card>
  );
}
