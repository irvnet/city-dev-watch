"use client";

import { useEffect, useRef, useState } from "react";
import { useStream } from "@langchain/react";
import type { LucideIcon } from "lucide-react";
import {
  CalendarDays,
  FileText,
  Hash,
  Landmark,
  Loader2,
  MapPin,
  Send,
  User,
} from "lucide-react";

import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";
import { Input } from "@/components/ui/input";
import { Markdown } from "@/components/markdown";
import { ScrollArea } from "@/components/ui/scroll-area";
import { cn } from "@/lib/utils";
import { extractCitations, getMessageText } from "@/lib/messages";

const API_URL = process.env.NEXT_PUBLIC_API_URL ?? "/api";

type StreamMessage = ReturnType<typeof useStream>["messages"][number];

// Each suggestion carries an icon for its *kind* of query — address, case, or
// agenda date — so the marker encodes structure rather than decorating.
const SUGGESTIONS: { label: string; prompt: string; icon: LucideIcon }[] = [
  {
    label: "240 Fairmount Ave",
    prompt: "What's proposed at 240 Fairmount Ave?",
    icon: MapPin,
  },
  {
    label: "Case Z2026-0025",
    prompt: "What is case Z2026-0025?",
    icon: Hash,
  },
  {
    label: "July 14 agenda",
    prompt: "What's on the July 14 Planning Board agenda?",
    icon: CalendarDays,
  },
];

// The three approval bodies this product watches — shown as a coverage key.
// Gold / orange / green, matching the original design's board swatches.
const BOARDS: { label: string; dot: string }[] = [
  { label: "Planning", dot: "bg-[#c9a227]" },
  { label: "Zoning", dot: "bg-[#e8825a]" },
  { label: "Historic", dot: "bg-[#8fb08a]" },
];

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
    <div className="bg-blueprint flex min-h-0 flex-1 flex-col">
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

      <div className="border-t border-white/10 bg-brand">
        <form
          onSubmit={onSubmit}
          className="mx-auto flex w-full max-w-3xl items-center gap-2.5 px-4 py-3"
        >
          <div className="flex flex-1 items-center gap-2.5 rounded-[3px] border border-black/10 bg-field pr-1.5 pl-4">
            <span
              aria-hidden
              className="font-mono text-base font-semibold text-orange"
            >
              ›
            </span>
            <Input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about a case, address, or board agenda…"
              disabled={isLoading}
              className="h-11 flex-1 border-0 bg-transparent px-0 text-field-foreground shadow-none placeholder:text-field-foreground/40 focus-visible:ring-0 dark:bg-transparent"
              autoFocus
            />
          </div>
          <Button
            type="submit"
            size="icon-lg"
            disabled={isLoading || input.trim().length === 0}
            className="size-11 rounded-[3px] bg-orange text-white hover:bg-orange-soft"
            aria-label="Send message"
          >
            {isLoading ? (
              <Loader2 className="size-4 animate-spin" />
            ) : (
              <Send className="size-4" />
            )}
          </Button>
        </form>
        <p className="pb-2.5 text-center font-mono text-[0.66rem] tracking-wide text-brand-foreground/45">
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
      {/* stamp mark — a rotated gold seal, like an official rubber stamp */}
      <div className="flex size-[74px] -rotate-6 items-center justify-center rounded-full border-[1.5px] border-gold">
        <Landmark className="size-8 rotate-6 text-gold-soft" />
      </div>
      <div className="space-y-1.5">
        <h2 className="font-heading text-2xl font-semibold tracking-tight">
          Track Jersey City development
        </h2>
        <p className="mx-auto max-w-md text-[0.98rem] text-muted-foreground">
          Ask about proposals, cases, and hearings across the Planning, Zoning,
          and Historic Preservation boards — grounded in the 2026 agendas.
        </p>
      </div>
      <div className="flex flex-wrap justify-center gap-2.5">
        {SUGGESTIONS.map((s) => (
          <button
            key={s.prompt}
            onClick={() => onPick(s.prompt)}
            className="group flex items-center gap-2 rounded-[3px] border bg-card px-4 py-2 font-mono text-[0.8rem] text-foreground transition-colors hover:border-orange-soft hover:bg-orange/10"
          >
            <s.icon className="size-3.5 text-orange-soft transition-transform group-hover:scale-110" />
            {s.label}
          </button>
        ))}
      </div>
      {/* coverage key — which boards this watch covers */}
      <div className="flex flex-wrap items-center justify-center gap-x-4 gap-y-1.5 border-t pt-4 text-[11px] font-medium tracking-wide text-muted-foreground uppercase">
        {BOARDS.map((b) => (
          <span key={b.label} className="inline-flex items-center gap-1.5">
            <span className={cn("size-1.5 rounded-full", b.dot)} />
            {b.label}
          </span>
        ))}
      </div>
    </div>
  );
}

function MessageRow({ message }: { message: StreamMessage }) {
  const isHuman = message.type === "human";
  // Raw tool results (retrieved agenda text) are internal — the answer and the
  // bottom source chips carry the provenance, so we don't render tool messages.
  if (message.type === "tool") return null;

  const text = getMessageText(message.content);
  // Only lift citation chips out of assistant answers, not the user's message.
  const { body, cases, sources } = isHuman
    ? { body: text, cases: [] as string[], sources: [] as string[] }
    : extractCitations(text);
  const hasCitations = cases.length > 0 || sources.length > 0;

  // A tool-calling assistant message often has no text body — skip the
  // empty row so we don't render an orphan avatar with nothing beside it.
  if (!isHuman && !body && !hasCitations) return null;

  return (
    <div
      className={cn(
        "flex w-full items-start gap-3",
        isHuman && "flex-row-reverse"
      )}
    >
      <div
        className={cn(
          "flex size-8 shrink-0 items-center justify-center rounded-full border",
          isHuman
            ? "border-border bg-secondary text-secondary-foreground"
            : "border-gold/60 text-gold-soft"
        )}
      >
        {isHuman ? <User className="size-4" /> : <Landmark className="size-4" />}
      </div>

      <div className={cn("flex max-w-[80%] flex-col gap-2", isHuman && "items-end")}>
        {body &&
          (isHuman ? (
            <div className="rounded-md rounded-tr-[2px] bg-primary px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap text-primary-foreground shadow-sm">
              {body}
            </div>
          ) : (
            <div className="rounded-md rounded-tl-[2px] border border-l-[3px] border-l-gold bg-card px-4 py-3 shadow-sm">
              <Markdown>{body}</Markdown>
            </div>
          ))}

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
      <div className="flex size-8 shrink-0 items-center justify-center rounded-full border border-gold/60 text-gold-soft">
        <Landmark className="size-4" />
      </div>
      <div className="flex items-center gap-2 rounded-md rounded-tl-[2px] border border-l-[3px] border-l-gold bg-card px-4 py-3 text-sm text-muted-foreground shadow-sm">
        <span className="flex gap-1">
          <span className="size-1.5 animate-bounce rounded-full bg-orange [animation-delay:-0.3s]" />
          <span className="size-1.5 animate-bounce rounded-full bg-orange [animation-delay:-0.15s]" />
          <span className="size-1.5 animate-bounce rounded-full bg-orange" />
        </span>
        Searching agendas…
      </div>
    </div>
  );
}
