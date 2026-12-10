import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: "DPRS — Document Processing & Review System",
  description: "Aplikasi lokal pemrosesan dan review dokumen klaim.",
};

// System fonts only: no external font download, so the app builds and runs offline.
export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="id" className="h-full antialiased">
      <body className="flex min-h-full flex-col bg-slate-50">{children}</body>
    </html>
  );
}
