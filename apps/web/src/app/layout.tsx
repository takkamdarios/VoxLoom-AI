import type { Metadata, Viewport } from "next";
import { SplashGate } from "@/components/brand/SplashGate";
import { Providers } from "@/components/Providers";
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

/** Prevents a flash of the wrong theme before React hydrates. */
const themeBootScript = `
(function(){
  try {
    var t = localStorage.getItem('voxloom_theme');
    if (t === 'dark' || t === 'light' || t === 'gold') {
      document.documentElement.setAttribute('data-theme', t);
      document.documentElement.style.colorScheme = (t === 'light') ? 'light' : 'dark';
    }
  } catch (e) {}
})();
`;

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en" data-theme="dark" suppressHydrationWarning>
      <head>
        <script dangerouslySetInnerHTML={{ __html: themeBootScript }} />
      </head>
      <body className="min-h-screen bg-bg text-fg antialiased">
        <Providers>
          <SplashGate>{children}</SplashGate>
        </Providers>
      </body>
    </html>
  );
}
