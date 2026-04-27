"use client";
import { useEffect, useState } from "react";
import Link from "next/link";
import { Package2, Link2, Calendar, Download, Loader2, History as HistoryIcon } from "lucide-react";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { listJobs, jobFileUrl, type JobResult } from "@/lib/api";

export default function HistoryPage() {
  const [jobs, setJobs] = useState<JobResult[]>([]);
  const [loading, setLoading] = useState(true);

  const refresh = async () => {
    setLoading(true);
    try {
      setJobs(await listJobs());
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => { refresh(); }, []);

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 md:px-8 md:py-10">
      <div className="flex items-center justify-between mb-6">
        <div>
          <h1 className="text-2xl md:text-3xl font-bold flex items-center gap-2">
            <HistoryIcon className="h-7 w-7 text-orange-500" />
            Histórico
          </h1>
          <p className="text-sm text-zinc-500 mt-1">Todos os cortes anteriores</p>
        </div>
        <Button variant="outline" onClick={refresh} disabled={loading}>
          {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : "🔄 Atualizar"}
        </Button>
      </div>

      {loading && jobs.length === 0 ? (
        <Card>
          <CardContent className="py-16 flex justify-center">
            <Loader2 className="h-8 w-8 animate-spin text-orange-500" />
          </CardContent>
        </Card>
      ) : jobs.length === 0 ? (
        <Card className="border-dashed">
          <CardContent className="py-16 text-center">
            <div className="text-4xl mb-3 opacity-30">📭</div>
            <div className="font-semibold">Nenhum job ainda</div>
            <p className="text-sm text-zinc-500 mt-1">
              Vá pra a <Link href="/" className="text-orange-600 underline">página principal</Link> pra começar
            </p>
          </CardContent>
        </Card>
      ) : (
        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {jobs.map((j) => <JobCard key={j.job_dir} job={j} />)}
        </div>
      )}
    </div>
  );
}

function JobCard({ job }: { job: JobResult }) {
  const ts = job.timestamp || job.job_dir;
  return (
    <Card className="group transition-all hover:-translate-y-1 hover:shadow-xl hover:shadow-orange-500/10">
      <CardContent className="p-5 space-y-3">
        <div className="flex items-start justify-between gap-2">
          <div className="min-w-0">
            <div className="flex items-center gap-1.5 text-xs text-zinc-500">
              <Calendar className="h-3 w-3" />
              {ts}
            </div>
            <div className="font-semibold truncate mt-0.5">{job.source || "—"}</div>
          </div>
          <Badge variant="default" className="shrink-0">{job.n_parts} peças</Badge>
        </div>

        <div className="flex items-center gap-3 text-xs text-zinc-600 dark:text-zinc-400">
          <span className="flex items-center gap-1"><Link2 className="h-3 w-3" /> {job.n_connectors ?? "—"} conectores</span>
          {job.beam_width && <span>beam {job.beam_width}</span>}
        </div>

        <div className="flex items-center gap-2 pt-1">
          <Button size="sm" variant="outline" className="flex-1" asChild>
            <Link href={`/history/${job.job_dir}`}>
              <Package2 className="h-3.5 w-3.5" /> Detalhes
            </Link>
          </Button>
          {job.has_zip && (
            <Button size="sm" variant="ghost" asChild>
              <a href={jobFileUrl(job.job_dir, "all_parts.zip")} download>
                <Download className="h-3.5 w-3.5" />
              </a>
            </Button>
          )}
        </div>
      </CardContent>
    </Card>
  );
}
