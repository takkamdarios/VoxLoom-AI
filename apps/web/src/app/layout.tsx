import type { Metadata, Viewport } from "next";
import { SplashGate } from "@/components/brand/SplashGate";
import "./globals.css";

export const metadata: Metadata = {
  title: { default: "VoxLoom AI", template: "%s · VoxLoom AI" },
  description: "VoxLoom AI — the multi-tenant AI social media operating system.",
  icons: {
    icon: [
      { url: "/favicon.ico", sizes: "any" },
      { url: "/brand/favicon.svg", type: "image/svg+xml" },
    ],
  },
};

export const viewport: Viewport = {
  themeColor: "#090E18",
  colorScheme: "dark",
};

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning>
      <body className="min-h-screen bg-bg text-fg antialiased">
        <SplashGate>{children}</SplashGate>
      </body>
    </html>
  );
}

