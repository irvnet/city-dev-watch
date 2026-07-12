import type { Metadata } from "next";
import { Space_Grotesk, IBM_Plex_Serif, IBM_Plex_Mono } from "next/font/google";
import "./globals.css";

// Space Grotesk — the display/heading face: geometric, modern, a touch of
// character. Paired with a serif body for editorial "public record" gravitas.
const spaceGrotesk = Space_Grotesk({
  variable: "--font-space-grotesk",
  subsets: ["latin"],
  display: "swap",
});

// IBM Plex Serif — body copy, matching the Obsidian-reading warmth.
const plexSerif = IBM_Plex_Serif({
  variable: "--font-plex-serif",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  display: "swap",
});

// IBM Plex Mono — case numbers, labels, and data.
const plexMono = IBM_Plex_Mono({
  variable: "--font-plex-mono",
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  display: "swap",
});

export const metadata: Metadata = {
  title: "Jersey City Development Watch",
  description:
    "A civic agent for tracking Jersey City Planning, Zoning, and Historic Preservation board agendas. Built on LangGraph + Next.js.",
};

// Apply the saved (or system) theme before paint to avoid a flash.
const themeInit = `(function(){try{var t=localStorage.getItem('theme');var d=t?t==='dark':window.matchMedia('(prefers-color-scheme: dark)').matches;if(d)document.documentElement.classList.add('dark');}catch(e){}})();`;

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html
      lang="en"
      suppressHydrationWarning
      className={`${spaceGrotesk.variable} ${plexSerif.variable} ${plexMono.variable} h-full`}
    >
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeInit }} />
      </head>
      <body className="min-h-full flex flex-col">{children}</body>
    </html>
  );
}
