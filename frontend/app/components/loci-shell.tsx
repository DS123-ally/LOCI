import Link from "next/link";
import { ReactNode } from "react";

const navItems = [
  { label: "Dashboard", href: "/dashboard" },
  { label: "Modules", href: "/modules" },
  { label: "Prompt Core", href: "/prompt-core" },
  { label: "System Logs", href: "/system-logs" },
];

const bottomItems = [
  { label: "Settings", href: "/settings" },
  { label: "Docs", href: "/docs" },
];

type LociShellProps = {
  children: ReactNode;
  title: string;
  rightLabel?: string;
};

export function LociShell({ children, title, rightLabel = "LOCAL" }: LociShellProps) {
  return (
    <main className="min-h-screen bg-[#f5f2eb] font-mono text-black">
      <div className="grid min-h-screen grid-cols-[150px_minmax(0,1fr)] grid-rows-[40px_minmax(0,1fr)]">
        <aside className="row-span-2 flex flex-col border-r-2 border-black bg-[#f5f2eb]">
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

          <div className="mt-auto grid gap-3 border-t-2 border-black p-3 text-xs font-black uppercase">
            {bottomItems.map((item) => (
              <Link className="flex items-center gap-2" href={item.href} key={item.label}>
                <span className="h-2 w-2 border-2 border-black bg-white" />
                {item.label}
              </Link>
            ))}
          </div>
        </aside>

        <header className="flex items-center justify-between border-b-2 border-black bg-[#f5f2eb] px-4 text-xs font-black uppercase">
          <Link className="flex items-center gap-2" href="/">
            <span className="grid h-5 w-5 place-items-center border-2 border-black bg-yellow-300 text-[10px]">
              L
            </span>
            {title}
          </Link>
          <span className="border-2 border-black bg-white px-2 py-1">{rightLabel}</span>
        </header>

        {children}
      </div>
    </main>
  );
}

