import type { Metadata } from "next";
import { JetBrains_Mono, Schibsted_Grotesk } from "next/font/google";
import { LeftChatDrawer } from "@/components/LeftChatDrawer";
import "./globals.css";

const schibsted = Schibsted_Grotesk({
  subsets: ["latin"],
  weight: ["400", "500", "600", "700", "800"],
  variable: "--font-sans",
});

const jetbrainsMono = JetBrains_Mono({
  subsets: ["latin"],
  weight: ["400", "500", "600"],
  variable: "--font-mono",
});

export const metadata: Metadata = {
  title: "FORGEBENCH — Autonomous SWE-Bench Task Factory & Self-Improving Agent Harness",
  description:
    "Turn any codebase into verified FAIL_TO_PASS coding benchmarks with isolated git worktrees, AST mutation testing, Qdrant deduplication, and RL orchestration.",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" className={`${schibsted.variable} ${jetbrainsMono.variable}`}>
      <body className="min-h-screen bg-forge-bg font-sans text-forge-ink antialiased">
        {children}
        <LeftChatDrawer />
      </body>
    </html>
  );
}
