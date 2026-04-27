"use client";
import { use, useEffect, useState } from "react";
import Link from "next/link";
import { ArrowLeft, Loader2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { ResultGrid } from "@/components/result-grid";
import { getJob, type JobResult } from "@/lib/api";

export default function JobDetailPage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = use(params);
  const [job, setJob] = useState<JobResult | null>(null);
  const [loading, setLoading] = useState(true);
  const [err, setErr] = useState<string | null>(null);

  useEffect(() => {
    getJob(id)
      .then((j) => {
        setJob(j);
        setLoading(false);
      })
      .catch((e: Error) => {
        setErr(e.message);
        setLoading(false);
      });
  }, [id]);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 md:px-8 md:py-10">
      <Button variant="ghost" asChild className="mb-4 -ml-2">
        <Link href="/history">
          <ArrowLeft className="h-4 w-4" />
          Voltar ao histórico
        </Link>
      </Button>

      {loading ? (
        <Card>
          <CardContent className="py-16 flex justify-center">
            <Loader2 className="h-8 w-8 animate-spin text-orange-500" />
          </CardContent>
        </Card>
      ) : err ? (
        <Card className="border-red-200">
          <CardContent className="p-6">
            <div className="font-semibold text-red-700">Erro ao carregar</div>
            <div className="text-sm text-zinc-600 mt-1">{err}</div>
          </CardContent>
        </Card>
      ) : job ? (
        <ResultGrid result={job} />
      ) : null}
    </div>
  );
}
