import Link from "next/link";

function RobotIllustration() {
  return (
    <div className="relative flex aspect-square w-full max-w-[420px] items-center justify-center">
      <div className="absolute inset-8 rounded-full border-2 border-black bg-[#f5f2eb]" />
      <div className="absolute right-8 top-8 h-12 w-12 rotate-12 border-2 border-black bg-red-500" />
      <div className="absolute bottom-14 left-8 h-10 w-10 border-2 border-black bg-green-500" />
      <div className="absolute left-12 top-16 h-8 w-8 -rotate-12 border-2 border-black bg-blue-500" />

      <div className="relative grid justify-items-center">
        <div className="h-8 w-4 border-2 border-black bg-black" />
        <div className="grid w-32 gap-2 border-2 border-black bg-white p-3">
          <div className="grid grid-cols-[1fr_1fr_auto] items-center gap-2">
            <div className="h-6 w-6 border-2 border-black bg-blue-500" />
            <div className="h-6 w-6 border-2 border-black bg-green-500" />
            <div className="h-8 w-2 border-2 border-black bg-black" />
          </div>
          <div className="h-3 border-2 border-black bg-red-500" />
          <div className="h-3 border-2 border-black bg-black" />
        </div>
        <div className="grid w-44 grid-cols-[28px_1fr_28px] items-center">
          <div className="h-14 border-2 border-black bg-red-500" />
          <div className="border-2 border-black bg-white p-3">
            <div className="grid h-12 grid-cols-3 border-2 border-black">
              <div className="bg-red-500" />
              <div className="border-x-2 border-black bg-blue-500" />
              <div className="bg-green-500" />
            </div>
          </div>
          <div className="h-14 border-2 border-black bg-blue-500" />
        </div>
        <div className="grid grid-cols-2 gap-4">
          <div className="h-16 w-7 border-2 border-black bg-black" />
          <div className="h-16 w-7 border-2 border-black bg-green-500" />
        </div>
      </div>
    </div>
  );
}

export default function LandingPage() {
  return (
    <main className="min-h-screen bg-[#f5f2eb] font-mono text-black">
      <nav className="flex items-center justify-between border-b-2 border-black bg-[#f5f2eb] px-6 py-4">
        <Link className="flex items-center gap-3 font-black uppercase" href="/">
          <span className="grid h-8 w-8 place-items-center border-2 border-black bg-yellow-300 text-lg">
            L
          </span>
          <span>LOCI</span>
        </Link>

        <div className="flex items-center gap-3">
          <Link
            className="border-2 border-black bg-white px-5 py-2 text-sm font-black uppercase"
            href="/dashboard"
          >
            Login
          </Link>
          <Link
            className="border-2 border-black bg-yellow-300 px-5 py-2 text-sm font-black uppercase"
            href="/dashboard?auth=signup"
          >
            Sign Up
          </Link>
        </div>
      </nav>

      <section className="flex min-h-[calc(100vh-66px)] items-center border-b-2 border-black bg-[#f5f2eb] px-6 py-12">
        <div className="mx-auto flex w-full max-w-7xl flex-col items-center gap-12 lg:flex-row lg:justify-between">
          <div className="w-full max-w-2xl">
            <div className="inline-block border-2 border-black bg-yellow-300 px-3 py-1 text-xs font-black uppercase">
              SYSTEM ONLINE
            </div>

            <h1 className="mt-6 text-5xl font-black uppercase leading-none sm:text-7xl lg:text-8xl">
              YOUR LOCAL
              <span className="mt-3 block w-fit border-2 border-black bg-yellow-300 px-3 pb-2 pt-1">
                INTELLIGENCE
              </span>
            </h1>

            <p className="mt-6 max-w-xl border-l-2 border-black pl-4 text-base font-black leading-7 sm:text-lg">
              Private, autonomous, strictly on-device. No cloud. No data
              leakage. Just raw compute.
            </p>

            <div className="mt-8 flex flex-col gap-4 sm:flex-row">
              <Link
                className="border-2 border-black bg-black px-6 py-4 text-center text-sm font-black uppercase text-white"
                href="/initialising"
              >
                Initialize Node
              </Link>
              <Link
                className="border-2 border-black bg-[#f5f2eb] px-6 py-4 text-center text-sm font-black uppercase"
                href="/dashboard"
              >
                Login
              </Link>
              <Link
                className="border-2 border-black bg-yellow-300 px-6 py-4 text-center text-sm font-black uppercase"
                href="/dashboard?auth=signup"
              >
                Sign Up
              </Link>
            </div>
          </div>

          <div className="flex w-full max-w-xl justify-center lg:justify-end">
            <RobotIllustration />
          </div>
        </div>
      </section>
    </main>
  );
}
