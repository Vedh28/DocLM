import { Navbar } from "@/components/layout/navbar";

const metrics = [
  { label: "Active sessions", value: "128" },
  { label: "Documents indexed", value: "3,214" },
  { label: "Tokens today", value: "1.2M" },
  { label: "Estimated cost", value: "$84.20" }
];

export default function DashboardPage() {
  return (
    <div className="min-h-screen">
      <Navbar />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <h1 className="text-3xl font-semibold">Operational dashboard</h1>
        <div className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-4">
          {metrics.map((metric) => (
            <div key={metric.label} className="rounded-2xl border border-white/10 bg-white/5 p-5">
              <p className="text-sm text-white/60">{metric.label}</p>
              <p className="mt-2 text-3xl font-semibold">{metric.value}</p>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}

