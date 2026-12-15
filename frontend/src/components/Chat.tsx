import { useEffect, useRef, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import ReactMarkdown from "react-markdown";
import clsx from "clsx";
import { MessageCircle, Send, Trash2 } from "lucide-react";
import { scanApi, streamChat } from "../lib/api";
import { queryClient } from "../lib/query";
import type { ChatMessage } from "../lib/types";
import { Spinner } from "./ui";

const SUGGESTIONS = ["Is this okay for my kids?", "Which ingredients should I worry about?", "How much is a sensible portion?", "Suggest a healthier swap"];

export function Chat({ scanId }: { scanId: string }) {
  const { data: history, isLoading } = useQuery({ queryKey: ["chat", scanId], queryFn: () => scanApi.chat(scanId) });
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [input, setInput] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const bottom = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (history) setMessages(history);
  }, [history]);
  useEffect(() => {
    bottom.current?.scrollIntoView({ behavior: "smooth", block: "nearest" });
  }, [messages]);

  async function send(text: string) {
    const msg = text.trim();
    if (!msg || busy) return;
    setInput("");
    setError(null);
    setBusy(true);
    const now = new Date().toISOString();
    setMessages((m) => [...m, { id: `u-${now}`, role: "user", content: msg, created_at: now }, { id: "streaming", role: "assistant", content: "", created_at: now, pending: true }]);
    try {
      await streamChat(scanId, msg, (delta) =>
        setMessages((m) => m.map((x) => (x.id === "streaming" ? { ...x, content: x.content + delta } : x))),
      );
      await queryClient.invalidateQueries({ queryKey: ["chat", scanId] });
    } catch (e) {
      setError((e as Error).message);
      setMessages((m) => m.filter((x) => x.id !== "streaming"));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="card flex h-[34rem] flex-col p-0">
      <div className="flex items-center justify-between border-b border-line px-5 py-4">
        <h2 className="flex items-center gap-2 font-bold">
          <MessageCircle className="h-5 w-5 text-basil-600" /> Ask about this product
        </h2>
        {messages.length > 0 && (
          <button
            className="btn-ghost p-2"
            title="Clear conversation"
            aria-label="Clear conversation"
            onClick={async () => {
              await scanApi.clearChat(scanId);
              setMessages([]);
              void queryClient.invalidateQueries({ queryKey: ["chat", scanId] });
            }}
          >
            <Trash2 className="h-4 w-4" />
          </button>
        )}
      </div>
      <div className="flex-1 space-y-3 overflow-y-auto px-5 py-4" data-testid="chat-log">
        {isLoading && <Spinner className="mx-auto h-5 w-5 text-muted" />}
        {!isLoading && messages.length === 0 && (
          <div className="space-y-2">
            <p className="text-sm text-muted">Get answers based on this exact label and your health profile.</p>
            {SUGGESTIONS.map((s) => (
              <button key={s} className="chip w-full justify-start bg-soft text-left hover:border-basil-500" onClick={() => send(s)}>
                {s}
              </button>
            ))}
          </div>
        )}
        {messages.map((m) => (
          <div key={m.id} className={clsx("flex", m.role === "user" ? "justify-end" : "justify-start")}>
            <div className={clsx("max-w-[88%] rounded-3xl px-4 py-2.5 text-sm", m.role === "user" ? "rounded-br-lg bg-basil-600 text-white" : "prose-chat rounded-bl-lg bg-soft")}>
              {m.role === "assistant" ? (
                m.content ? <ReactMarkdown>{m.content}</ReactMarkdown> : <Spinner className="h-4 w-4 text-muted" />
              ) : (
                m.content
              )}
            </div>
          </div>
        ))}
        {error && <p className="text-sm text-tomato">{error}</p>}
        <div ref={bottom} />
      </div>
      <form
        className="flex gap-2 border-t border-line p-3"
        onSubmit={(e) => {
          e.preventDefault();
          void send(input);
        }}
      >
        <input className="input rounded-full" placeholder="Ask a question…" value={input} maxLength={1000} onChange={(e) => setInput(e.target.value)} aria-label="Chat message" />
        <button className="btn-primary h-12 w-12 shrink-0 p-0" disabled={busy || !input.trim()} aria-label="Send">
          {busy ? <Spinner className="h-4 w-4" /> : <Send className="h-4 w-4" />}
        </button>
      </form>
    </div>
  );
}
