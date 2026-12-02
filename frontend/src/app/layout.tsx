import type { Metadata } from "next";
import "./globals.css";
import { AppShell } from "@/components/AppShell";
import "@arcgis/core/assets/esri/themes/light/main.css";

export const metadata: Metadata = {
  title: "ASTRA | Supply Chain Intelligence & Resilience Platform",
  description:
    "Autonomous Supply Chain Transformation, Resilience & Adaptive Intelligence Platform",
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en">
      <head>
        <link rel="preconnect" href="https://fonts.googleapis.com" />
        <link rel="preconnect" href="https://fonts.gstatic.com" crossOrigin="anonymous" />
        <link
          href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;500;600&display=swap"
          rel="stylesheet"
        />
      </head>
      <body className="min-h-screen bg-astra-canvas font-sans text-astra-text">
        <AppShell>{children}</AppShell>
      </body>
    </html>
  );
}
