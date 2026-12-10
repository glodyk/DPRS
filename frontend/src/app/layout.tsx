import type { Metadata } from "next";

import "./globals.css";

export const metadata: Metadata = {
  title: { default: "DPRS — Document Processing & Review System", template: "%s · DPRS" },
  description: "Aplikasi lokal pemrosesan dan review dokumen klaim.",
};

// System fonts only: no external font download, so the app builds and runs offline.
export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="id" className="h-full antialiased">
      <body className="min-h-full bg-slate-50">{children}</body>
    </html>
  );
}
