import Link from "next/link";

const navItems = [
  { label: "Dashboard", href: "/dashboard" },
  { label: "Modules", href: "/modules" },
  { label: "Prompt Core", href: "/prompt-core" },
  { label: "System Logs", href: "/system-logs" },
];

const bootSteps = [
  "System boot",
  "Dependency checks",
  "Agent initialization",
  "Progress feedback",
  "Dashboard handoff",
];

function RobotIcon() {
  return (
    <div className="grid h-24 w-24 place-items-center border-2 border-black bg-[#f5f2eb]">
      <div className="grid justify-items-center">
        <div className="h-3 w-2 border-2 border-black bg-black" />
        <div className="grid w-12 gap-1 border-2 border-black bg-white p-1">
          <div className="grid grid-cols-3 gap-1">
            <div className="h-3 border-2 border-black bg-yellow-300" />
            <div className="h-3 border-2 border-black bg-white" />
            <div className="h-3 border-2 border-black bg-black" />
          </div>
          <div className="h-2 border-2 border-black bg-yellow-300" />
        </div>
        <div className="grid w-16 grid-cols-[10px_1fr_10px] items-center">
          <div className="h-7 border-2 border-black bg-yellow-300" />
          <div className="border-2 border-black bg-white p-1">
            <div className="h-6 border-2 border-black bg-black" />
          </div>
          <div className="h-7 border-2 border-black bg-yellow-300" />
        </div>
        <div className="grid grid-cols-2 gap-2">
          <div className="h-6 w-3 border-2 border-black bg-black" />
          <div className="h-6 w-3 border-2 border-black bg-yellow-300" />
        </div>
      </div>
    </div>
  );
}

export default function InitialisingPage() {
  return (
    <main className="min-h-screen bg-[#f5f2eb] font-mono text-black">
      <div className="grid min-h-screen grid-cols-[150px_minmax(0,1fr)] grid-rows-[40px_minmax(0,1fr)] pb-8">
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
            <Link className="block py-2" href="/dashboard">
              Dashboard
            </Link>
          </div>
        </aside>

        <header className="flex items-center justify-end gap-4 border-b-2 border-black bg-[#f5f2eb] px-4 text-xs font-black uppercase">
          <span>SYNC</span>
          <span className="grid h-6 w-6 place-items-center border-2 border-black bg-white">
            01
          </span>
        </header>

        <section className="grid place-items-center bg-[#f5f2eb] px-6 py-8">
          <div className="grid w-full max-w-[400px] justify-items-center gap-4">
            <RobotIcon />

            <div className="w-full border-2 border-black bg-[#f5f2eb] p-6">
              <h1 className="text-2xl font-black uppercase leading-none">
                INITIALISING NODE
              </h1>

              <div className="mt-5 h-5 border-2 border-black bg-[#f5f2eb]">
                <div className="h-full w-[72%] bg-black" />
              </div>

              <ol className="mt-5 grid gap-3 text-xs font-black uppercase">
                {bootSteps.map((step, index) => (
                  <li className="flex items-center gap-3" key={step}>
                    <span className="grid h-6 w-8 place-items-center border-2 border-black bg-white">
                      {index + 1}
                    </span>
                    <span>{step}</span>
                  </li>
                ))}
              </ol>

              <div className="mt-6 flex justify-end">
                <Link
                  className="border-2 border-black bg-black px-5 py-3 text-xs font-black uppercase text-white"
                  href="/dashboard"
                >
                  ENTER DASHBOARD
                </Link>
              </div>
            </div>
          </div>
        </section>

        <footer className="fixed bottom-0 left-0 right-0 flex h-8 items-center justify-center gap-2 border-t-2 border-black bg-[#f5f2eb] text-xs font-black uppercase">
          <span className="border-2 border-black bg-black px-3 py-1 text-white">
            SELF OFFLINE
          </span>
          <span className="border-2 border-black bg-white px-3 py-1">
            NO CLOUD
          </span>
          <span className="border-2 border-black bg-yellow-300 px-3 py-1">
            RAW COMPUTE
          </span>
        </footer>
      </div>
    </main>
  );
}
