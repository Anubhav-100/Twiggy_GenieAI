import { UtensilsCrossed } from "lucide-react";

export function App() {
  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur px-6 py-4 flex items-center justify-between">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-amber-500/20 border border-amber-400/40 flex items-center justify-center text-amber-400">
            <UtensilsCrossed className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold tracking-tight text-white">Twiggy Genie</h1>
            <p className="text-xs text-slate-400">MCP-powered food ordering assistant</p>
          </div>
        </div>
        <span className="text-xs px-2.5 py-1 rounded-full bg-emerald-500/10 text-emerald-400 border border-emerald-500/30">
          Ready
        </span>
      </header>

      <main className="flex-1 max-w-7xl w-full mx-auto p-4 md:p-6 grid grid-cols-1 lg:grid-cols-12 gap-6">
        <section
          aria-label="Chat workspace"
          className="lg:col-span-7 rounded-2xl border border-slate-800 bg-slate-900/50 p-5 flex flex-col"
        >
          <h2 className="text-sm font-medium text-slate-300">Genie Chat</h2>
          <p className="text-xs text-slate-500 mt-1">
            Ask Genie for dishes matching your diet, allergens, budget, and delivery ETA.
          </p>
        </section>

        <aside
          aria-label="Commerce sidebar"
          className="lg:col-span-5 space-y-6"
        >
          <div className="rounded-2xl border border-slate-800 bg-slate-900/50 p-5">
            <h2 className="text-sm font-medium text-slate-300">Live Cart &amp; Checkout</h2>
          </div>
          <div className="rounded-2xl border border-slate-800 bg-slate-900/50 p-5">
            <h2 className="text-sm font-medium text-slate-300">Tool Call Trace</h2>
          </div>
        </aside>
      </main>
    </div>
  );
}
export default App;
