"use client";

import { Landmark } from "lucide-react";

import { Chat } from "@/components/chat";
import { ThemeToggle } from "@/components/theme-toggle";

const ASSISTANT_ID =
  process.env.NEXT_PUBLIC_ASSISTANT_ID ?? "jc_dev_watch";

export default function Page() {
  return (
    <main className="flex h-dvh flex-col">
      <header className="bg-brand text-brand-foreground">
        <div className="mx-auto flex w-full max-w-3xl items-center gap-3 px-4 py-3">
          <div className="flex size-9 items-center justify-center rounded-md bg-white/10 ring-1 ring-white/15">
            <Landmark className="size-5" />
          </div>
          <div className="min-w-0 leading-tight">
            <h1 className="font-heading text-[0.95rem] font-semibold tracking-tight">
              Jersey City Development Watch
            </h1>
            <p className="truncate text-xs text-brand-foreground/70">
              2026 Planning, Zoning &amp; Historic Preservation agendas
            </p>
          </div>
          <div className="ml-auto flex items-center gap-1">
            <ThemeToggle />
          </div>
        </div>
        {/* civic gold accent rule */}
        <div className="h-0.5 bg-gold" />
      </header>

      <Chat assistantId={ASSISTANT_ID} />
    </main>
  );
}
