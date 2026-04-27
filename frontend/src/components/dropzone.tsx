"use client";
import { useDropzone } from "react-dropzone";
import { Upload, FileBox } from "lucide-react";
import { cn } from "@/lib/utils";

export function Dropzone({
  onFile,
  filename,
  className,
}: {
  onFile: (file: File) => void;
  filename?: string | null;
  className?: string;
}) {
  const { getRootProps, getInputProps, isDragActive } = useDropzone({
    accept: { "model/stl": [".stl"], "application/octet-stream": [".stl"] },
    maxFiles: 1,
    multiple: false,
    onDrop: (files) => files[0] && onFile(files[0]),
  });

  return (
    <div
      {...getRootProps()}
      className={cn(
        "group relative cursor-pointer rounded-2xl border-2 border-dashed p-8 text-center transition-all",
        isDragActive
          ? "border-orange-500 bg-orange-50 scale-[1.02] dark:bg-orange-950/30"
          : "border-zinc-300 bg-white/50 hover:border-orange-400 hover:bg-orange-50/50 dark:border-zinc-700 dark:bg-zinc-900/50 dark:hover:border-orange-600 dark:hover:bg-orange-950/20",
        className,
      )}
    >
      <input {...getInputProps()} />
      {filename ? (
        <div className="flex flex-col items-center gap-2">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-orange-500 to-amber-500 text-white shadow-lg shadow-orange-500/30">
            <FileBox className="h-7 w-7" />
          </div>
          <div className="font-medium text-zinc-900 dark:text-zinc-100">{filename}</div>
          <div className="text-xs text-zinc-500">Clique ou arraste pra trocar</div>
        </div>
      ) : (
        <div className="flex flex-col items-center gap-3">
          <div className="flex h-14 w-14 items-center justify-center rounded-2xl bg-gradient-to-br from-orange-100 to-amber-100 text-orange-600 group-hover:from-orange-500 group-hover:to-amber-500 group-hover:text-white transition-all dark:from-orange-950 dark:to-amber-950 dark:text-orange-300">
            <Upload className="h-7 w-7" />
          </div>
          <div>
            <div className="font-semibold text-zinc-900 dark:text-zinc-100">
              {isDragActive ? "Solte o arquivo aqui" : "Arraste seu STL ou clique"}
            </div>
            <div className="mt-1 text-xs text-zinc-500">.stl até ~100MB</div>
          </div>
        </div>
      )}
    </div>
  );
}
