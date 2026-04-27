"use client";
import { useState, useRef, useEffect } from "react";
import { Send, Sparkles, Loader2, Bot, User, Trash2 } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Badge } from "@/components/ui/badge";
import { Dialog, DialogContent, DialogDescription, DialogTitle, DialogTrigger } from "@/components/ui/dialog";
import { useApp } from "@/lib/store";
import { chatWithAI } from "@/lib/api";
import { toast } from "sonner";

const SUGGESTIONS = [
  "Quero esta peça bem resistente, ajusta",
  "Configure pra qualidade máxima",
  "Reduza o tempo ao máximo",
  "Tenho uma A1 mini, ajusta o volume",
  "O encaixe vai ficar muito apertado?",
];

export function AIChatButton() {
  const [open, setOpen] = useState(false);
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild>
        <Button
          size="lg"
          className="fixed bottom-6 right-6 h-14 w-14 rounded-full !p-0 shadow-2xl shadow-orange-500/40 z-30 animate-glow"
        >
          <Sparkles className="h-6 w-6" />
        </Button>
      </DialogTrigger>
      <DialogContent className="max-w-2xl p-0 overflow-hidden">
        <DialogTitle className="sr-only">Assistente Gemini</DialogTitle>
        <DialogDescription className="sr-only">
          Chat com a IA Gemini que pode ajustar os parâmetros automaticamente.
        </DialogDescription>
        <ChatPanel onClose={() => setOpen(false)} />
      </DialogContent>
    </Dialog>
  );
}

function ChatPanel({ onClose }: { onClose: () => void }) {
  const { params, meshStats, chatHistory, pushChat, resetChat, setParams } = useApp();
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const scrollRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: "smooth" });
  }, [chatHistory.length, loading]);

  const send = async (text?: string) => {
    const message = (text ?? input).trim();
    if (!message || loading) return;
    setInput("");
    pushChat({ role: "user", content: message });
    setLoading(true);
    try {
      const r = await chatWithAI(message, chatHistory, params, meshStats);
      pushChat({ role: "model", content: r.text });
      if (r.updated_params) {
        setParams(r.updated_params as never);
        const changed = Object.entries(r.updated_params)
          .map(([k, v]) => `${k} → ${v}`)
          .join(", ");
        toast.success("Parâmetros atualizados pela IA", { description: changed });
      }
    } catch (e) {
      pushChat({ role: "model", content: `❌ Erro: ${(e as Error).message}` });
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="flex flex-col h-[600px]">
      <div className="flex items-center gap-3 p-4 border-b border-zinc-200 dark:border-zinc-800 gradient-bg">
        <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-white/20">
          <Sparkles className="h-5 w-5 text-white" />
        </div>
        <div className="flex-1">
          <div className="font-bold text-white">Assistente Gemini</div>
          <div className="text-xs text-white/80">Pergunte ou peça ajustes</div>
        </div>
        {chatHistory.length > 0 && (
          <Button
            size="sm"
            variant="ghost"
            className="!text-white hover:!bg-white/10"
            onClick={resetChat}
          >
            <Trash2 className="h-4 w-4" />
          </Button>
        )}
      </div>

      <div ref={scrollRef} className="flex-1 overflow-y-auto p-4 space-y-3 bg-zinc-50/50 dark:bg-zinc-950/50">
        {chatHistory.length === 0 && !loading && (
          <div className="flex flex-col items-center justify-center h-full text-center space-y-4">
            <div className="flex h-16 w-16 items-center justify-center rounded-2xl gradient-bg shadow-xl shadow-orange-500/30 animate-float">
              <Bot className="h-8 w-8 text-white" />
            </div>
            <div>
              <div className="font-semibold text-zinc-900 dark:text-zinc-100">Como posso ajudar?</div>
              <div className="text-sm text-zinc-500 mt-1">
                Posso ajustar os parâmetros automaticamente
              </div>
            </div>
            <div className="flex flex-wrap gap-2 justify-center max-w-md">
              {SUGGESTIONS.map((s) => (
                <button
                  key={s}
                  onClick={() => send(s)}
                  className="text-xs px-3 py-1.5 rounded-full border border-zinc-300 hover:border-orange-400 hover:bg-orange-50 transition-colors dark:border-zinc-700 dark:hover:border-orange-600 dark:hover:bg-orange-950/40"
                >
                  {s}
                </button>
              ))}
            </div>
          </div>
        )}
        {chatHistory.map((m, i) => <Message key={i} role={m.role} content={m.content} />)}
        {loading && (
          <div className="flex items-start gap-3">
            <div className="flex h-8 w-8 items-center justify-center rounded-xl gradient-bg shrink-0">
              <Sparkles className="h-4 w-4 text-white" />
            </div>
            <Card className="px-4 py-3 inline-flex">
              <Loader2 className="h-4 w-4 animate-spin text-orange-500" />
            </Card>
          </div>
        )}
      </div>

      <div className="p-3 border-t border-zinc-200 dark:border-zinc-800 bg-white dark:bg-zinc-950">
        <div className="flex gap-2">
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                send();
              }
            }}
            placeholder="Pergunte algo ou peça um ajuste…"
            rows={1}
            className="flex-1 resize-none rounded-lg border border-zinc-200 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-orange-500 dark:border-zinc-800 dark:bg-zinc-900"
          />
          <Button onClick={() => send()} disabled={loading || !input.trim()} size="icon">
            <Send className="h-4 w-4" />
          </Button>
        </div>
      </div>
    </div>
  );
}

function Message({ role, content }: { role: string; content: string }) {
  const isUser = role === "user";
  return (
    <div className={`flex items-start gap-3 ${isUser ? "flex-row-reverse" : ""}`}>
      <div
        className={`flex h-8 w-8 items-center justify-center rounded-xl shrink-0 ${
          isUser ? "bg-zinc-900 dark:bg-zinc-100" : "gradient-bg"
        }`}
      >
        {isUser ? (
          <User className="h-4 w-4 text-white dark:text-zinc-900" />
        ) : (
          <Sparkles className="h-4 w-4 text-white" />
        )}
      </div>
      <Card className={`max-w-[80%] ${isUser ? "bg-orange-50 border-orange-200 dark:bg-orange-950/40 dark:border-orange-900" : ""}`}>
        <CardContent className="px-4 py-2.5">
          <div className="prose prose-sm dark:prose-invert whitespace-pre-wrap text-sm">
            {content}
          </div>
        </CardContent>
      </Card>
    </div>
  );
}
