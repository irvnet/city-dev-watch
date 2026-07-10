"use client";

import { useEffect, useRef, useState } from "react";
import { useStream } from "@langchain/react";
import {
  FileSearch,
  FileText,
  Hash,
  Landmark,
  Loader2,
  Search,
  Send,
  User,
  Wrench,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import { extractCitations, getMessageText, toolLabel } from "@/lib/messages";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "/api";

type StreamMessage = ReturnType<typeof useStream>["messages"][number];

const SUGGESTIONS = [
  {
    label: "240 Fairmount Ave",
    prompt: "What's proposed at 240 Fairmount Ave?",
  },
  {
    label: "Case Z2026-0025",
    prompt: "What is case Z2026-0025?",
  },
  {
    label: "July 14 agenda",
    prompt: "What's on the July 14 Planning Board agenda?",
  },
];

function toolIcon(name?: string) {
  if (name === "search_agendas") return <FileSearch className="size-3.5" />;
  if (name === "retrieve_information") return <FileText className="size-3.5" />;
  if (name?.startsWith("tavily")) return <Search className="size-3.5" />;
  return <Wrench className="size-3.5" />;
}

export function Chat({ assistantId }: { assistantId: string }) {
  const stream = useStream({ apiUrl: API_URL, assistantId });
  const { messages, isLoading, error } = stream;

  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, isLoading]);

  const send = (text: string) => {
    const content = text.trim();
    if (!content || isLoading) return;
    stream.submit({ messages: [{ type: "human", content }] });
    setInput("");
  };

  const onSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    send(input);
  };

  return (
    <div className="flex min-h-0 flex-1 flex-col bg-gradient-to-b from-muted/30 to-background">
      <ScrollArea className="flex-1">
        <div className="mx-auto flex w-full max-w-3xl flex-col gap-5 px-4 py-6">
          {messages.length === 0 && <EmptyState onPick={send} />}

          {messages.map((message, i) => (
            <MessageRow key={message.id ?? i} message={message} />
          ))}

          {isLoading && <ThinkingRow />}

          {error != null && (
            <Card className="border-destructive/40 bg-destructive/5">
              <CardContent className="text-sm text-destructive">
                {error instanceof Error ? error.message : "Something went wrong."}
              </CardContent>
            </Card>
          )}

          <div ref={endRef} />
        </div>
      </ScrollArea>

      <div className="border-t bg-background/80 backdrop-blur">
        <form
          onSubmit={onSubmit}
          className="mx-auto flex w-full max-w-3xl items-center gap-2 px-4 py-3"
        >
          <Input
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask about a case, address, or board agenda…"
            disabled={isLoading}
            className="h-11 rounded-xl shadow-sm"
            autoFocus
          />
          <Button
            type="submit"
            size="icon-lg"
            disabled={isLoading || input.trim().length === 0}
            className="size-11 rounded-xl"
            aria-label="Send message"
          >
            {isLoading ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <Send className="size-4" />
            )}
          </Button>
        </form>
        <p className="pb-2 text-center text-[11px] text-muted-foreground">
          Answers are drawn from official 2026 board agendas. Verify against the
          public record before acting.
        </p>
      </div>
    </div>
  );
}

function EmptyState({ onPick }: { onPick: (prompt: string) => void }) {
  return (
    <div className="mt-8 flex flex-col items-center gap-6 text-center">
      <div className="flex size-16 items-center justify-center rounded-2xl bg-primary text-primary-foreground shadow-sm ring-1 ring-primary/20">
        <Landmark className="size-8" />
      </div>
      <div className="space-y-1.5">
        <h2 className="font-heading text-xl font-semibold tracking-tight">
          Track Jersey City development
        </h2>
        <p className="mx-auto max-w-sm text-sm text-muted-foreground">
          Ask about proposals, cases, and hearings across the Planning, Zoning,
          and Historic Preservation boards — grounded in the 2026 agendas.
        </p>
      </div>
      <div className="flex flex-wrap justify-center gap-2">
        {SUGGESTIONS.map((s) => (
          <button
            key={s.prompt}
            onClick={() => onPick(s.prompt)}
            className="group flex items-center gap-2 rounded-full border bg-card px-3.5 py-1.5 text-sm text-foreground shadow-sm transition-colors hover:border-primary/40 hover:bg-accent"
          >
            <FileText className="size-3.5 text-primary transition-transform group-hover:scale-110" />
            {s.label}
          </button>
        ))}
      </div>
    </div>
  );
}

function MessageRow({ message }: { message: StreamMessage }) {
  const isHuman = message.type === "human";
  const isTool = message.type === "tool";
  const text = getMessageText(message.content);
  // Only lift citation chips out of assistant answers, not the user's message.
  const { body, cases, sources } = isHuman
    ? { body: text, cases: [] as string[], sources: [] as string[] }
    : extractCitations(text);
  const hasCitations = cases.length > 0 || sources.length > 0;

  // A tool-calling assistant message often has no text body — skip the
  // empty row so we don't render an orphan avatar with nothing beside it.
  if (!isHuman && !isTool && !body && !hasCitations) return null;

  if (isTool) {
    return (
      <div className="w-full pl-11">
        <details className="group rounded-lg border bg-card/40 text-sm">
          <summary className="flex cursor-pointer list-none items-center gap-2 px-3 py-2 text-xs text-muted-foreground transition-colors hover:bg-muted/50">
            <span className="opacity-70">{toolIcon(message.name)}</span>
            <span className="font-medium">{toolLabel(message.name)}</span>
            <span className="text-muted-foreground/70">· retrieved text</span>
            <span className="ml-auto transition-transform group-open:rotate-180">
              ⌄
            </span>
          </summary>
          <pre className="max-h-64 overflow-auto border-t bg-muted/30 px-3 py-3 font-mono text-xs leading-relaxed whitespace-pre-wrap text-muted-foreground">
            {text}
          </pre>
        </details>
      </div>
    );
  }

  return (
    <div
      className={cn(
        "flex w-full items-start gap-3",
        isHuman && "flex-row-reverse"
      )}
    >
      <div
        className={cn(
          "flex size-8 shrink-0 items-center justify-center rounded-full ring-1",
          isHuman
            ? "bg-secondary text-secondary-foreground ring-border"
            : "bg-primary text-primary-foreground ring-primary/20"
        )}
      >
        {isHuman ? <User className="size-4" /> : <Landmark className="size-4" />}
      </div>

      <div className={cn("flex max-w-[80%] flex-col gap-2", isHuman && "items-end")}>
        {body && (
          <div
            className={cn(
              "rounded-2xl px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap shadow-sm",
              isHuman
                ? "rounded-tr-sm bg-primary text-primary-foreground"
                : "rounded-tl-sm border bg-card text-card-foreground"
            )}
          >
            {body}
          </div>
        )}

        {hasCitations && (
          <div className="flex flex-wrap items-center gap-1.5 pl-1">
            <span className="text-[11px] font-medium uppercase tracking-wide text-muted-foreground">
              Sources
            </span>
            {cases.map((c) => (
              <span
                key={`case-${c}`}
                className="inline-flex items-center gap-1 rounded-md border border-primary/25 bg-primary/5 px-2 py-0.5 text-xs font-medium text-primary"
              >
                <Hash className="size-3" />
                {c}
              </span>
            ))}
            {sources.map((s) => (
              <span
                key={`src-${s}`}
                className="inline-flex items-center gap-1 rounded-md border bg-muted/50 px-2 py-0.5 text-xs text-muted-foreground"
              >
                <FileText className="size-3" />
                {s}
              </span>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

function ThinkingRow() {
  return (
    <div className="flex w-full items-start gap-3">
      <div className="flex size-8 shrink-0 items-center justify-center rounded-full bg-primary text-primary-foreground ring-1 ring-primary/20">
        <Landmark className="size-4" />
      </div>
      <div className="flex items-center gap-2 rounded-2xl rounded-tl-sm border bg-card px-4 py-3 text-sm text-muted-foreground shadow-sm">
        <span className="flex gap-1">
          <span className="size-1.5 animate-bounce rounded-full bg-primary [animation-delay:-0.3s]" />
          <span className="size-1.5 animate-bounce rounded-full bg-primary [animation-delay:-0.15s]" />
          <span className="size-1.5 animate-bounce rounded-full bg-primary" />
        </span>
        Searching agendas…
      </div>
    </div>
  );
}
