import { Navbar } from "@/components/layout/navbar";

const sections = [
  "Users",
  "Documents",
  "Agent Configuration",
  "Usage Analytics",
  "Request Logs"
];

export default function AdminPage() {
  return (
    <div className="min-h-screen">
      <Navbar />
      <main className="mx-auto max-w-6xl px-6 py-10">
        <h1 className="text-3xl font-semibold">Admin console</h1>
        <div className="mt-6 grid gap-4 md:grid-cols-2 xl:grid-cols-3">
          {sections.map((section) => (
            <div key={section} className="rounded-2xl border border-white/10 bg-white/5 p-5">
              <p className="text-lg font-medium">{section}</p>
              <p className="mt-2 text-sm text-white/65">Ready for real backend integration.</p>
            </div>
          ))}
        </div>
      </main>
    </div>
  );
}

