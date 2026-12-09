import { BackendStatus } from "@/components/backend-status";

export default function Home() {
  return (
    <main className="flex flex-1 flex-col items-center gap-8 px-6 py-16">
      <header className="text-center">
        <h1 className="text-3xl font-bold tracking-tight text-slate-900">DPRS</h1>
        <p className="mt-2 text-slate-600">Document Processing &amp; Review System</p>
        <p className="mt-1 text-xs text-slate-400">Milestone 1 · Project Foundation</p>
      </header>
      <BackendStatus />
    </main>
  );
}
