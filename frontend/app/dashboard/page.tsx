import Link from "next/link";

const navItems = [
  { label: "Dashboard", href: "/dashboard" },
  { label: "Modules", href: "/dashboard" },
  { label: "Prompt Core", href: "/dashboard" },
  { label: "System Logs", href: "/dashboard" },
];

const quickStartCards = [
  {
    title: "New Code Project",
    description: "Start a local build workspace with isolated runtime tools.",
  },
  {
    title: "Data Analysis",
    description: "Inspect files, summarize records, and process data on-device.",
  },
  {
    title: "System Check",
    description: "Run dependency checks and verify node readiness.",
  },
];

const architectureCards = [
  {
    title: "100% Air-Gapped",
    description: "No cloud calls. No remote execution.",
  },
  {
    title: "Zero Latency",
    description: "Local response loop for immediate work.",
  },
  {
    title: "Model Agnostic",
    description: "Designed around swappable local intelligence.",
  },
];

export default function DashboardPage() {
  return (
    <main className="min-h-screen bg-[#f5f2eb] font-mono text-black">
      <div className="grid min-h-screen grid-cols-[150px_minmax(0,1fr)] grid-rows-[40px_minmax(0,1fr)]">
        <aside className="row-span-2 border-r-2 border-black bg-[#f5f2eb]">
          <Link
            className="flex h-10 items-center gap-2 border-b-2 border-black px-3 text-xs font-black uppercase"
            href="/"
          >
            <span className="grid h-5 w-5 place-items-center border-2 border-black bg-yellow-300 text-[10px]">
              L
            </span>
            LOCI
          </Link>

          <div className="border-b-2 border-black p-2">
            <Link
              className="block border-2 border-black bg-yellow-300 px-2 py-2 text-center text-xs font-black uppercase"
              href="/initialising"
            >
              + New Session
            </Link>
          </div>

          <nav className="grid gap-3 p-3 text-xs font-black uppercase">
            {navItems.map((item) => (
              <Link className="flex items-center gap-2" href={item.href} key={item.label}>
                <span className="h-2 w-2 border-2 border-black bg-white" />
                {item.label}
              </Link>
            ))}
          </nav>

          <div className="mt-8 border-t-2 border-black p-3 text-xs font-black uppercase">
            <Link className="block py-2" href="/">
              Landing
            </Link>
            <Link className="block py-2" href="/initialising">
              Init
            </Link>
          </div>
        </aside>

        <header className="flex items-center justify-between border-b-2 border-black bg-[#f5f2eb] px-4 text-xs font-black uppercase">
          <Link className="flex items-center gap-2" href="/">
            <span className="grid h-6 w-6 place-items-center border-2 border-black bg-yellow-300 text-[10px]">
              L
            </span>
            LOCI
          </Link>

          <div className="flex items-center gap-4">
            <span>SYNC</span>
            <span className="border-2 border-black bg-white px-2 py-1">
              ID 01
            </span>
          </div>
        </header>

        <section className="bg-[#f5f2eb] p-6">
          <div className="grid gap-8">
            <section className="border-2 border-black bg-[#f5f2eb] p-5">
              <div className="mb-4 flex items-center justify-between border-b-2 border-black pb-3">
                <h1 className="text-2xl font-black uppercase">Quick Start</h1>
                <span className="border-2 border-black bg-yellow-300 px-3 py-1 text-xs font-black uppercase">
                  Ready
                </span>
              </div>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                {quickStartCards.map((card) => (
                  <Link
                    className="min-h-40 border-2 border-black bg-white p-4 hover:bg-yellow-300"
                    href="/initialising"
                    key={card.title}
                  >
                    <h2 className="text-lg font-black uppercase">{card.title}</h2>
                    <p className="mt-4 text-xs font-bold uppercase leading-5">
                      {card.description}
                    </p>
                  </Link>
                ))}
              </div>
            </section>

            <section className="border-2 border-black bg-[#f5f2eb] p-5">
              <div className="mb-4 border-b-2 border-black pb-3">
                <h2 className="text-2xl font-black uppercase">Architecture</h2>
              </div>

              <div className="grid grid-cols-1 gap-4 lg:grid-cols-3">
                {architectureCards.map((card) => (
                  <article
                    className="min-h-32 border-2 border-black bg-[#f5f2eb] p-4"
                    key={card.title}
                  >
                    <h3 className="text-base font-black uppercase">{card.title}</h3>
                    <p className="mt-4 text-xs font-bold uppercase leading-5">
                      {card.description}
                    </p>
                  </article>
                ))}
              </div>
            </section>
          </div>
        </section>
      </div>
    </main>
  );
}
