import { AlertTriangle, CheckCircle2, Wrench } from "lucide-react";
import type { ToolCallEvent } from "../types/commerce";

interface ToolCallTraceProps {
  events: ToolCallEvent[];
}

function summarizeResult(result: unknown): string {
  if (result == null) return "No output";
  if (typeof result === "string") return result;
  if (typeof result === "object") {
    const obj = result as Record<string, unknown>;
    if (obj.error && obj.detail) return String(obj.detail);
    if (typeof obj.total === "number" && Array.isArray(obj.restaurants)) {
      return `Found ${obj.total} restaurant(s)`;
    }
    if (typeof obj.total === "number" && Array.isArray(obj.dishes)) {
      return `Loaded ${obj.total} dish(es)`;
    }
    if (typeof obj.subtotal === "number" && Array.isArray(obj.items)) {
      return `${obj.items.length} item(s) • Subtotal ₹${obj.subtotal}`;
    }
    if (typeof obj.confirmation_id === "string") {
      return `Preview ready • Total ₹${obj.total ?? "?"} • ETA ${obj.eta_minutes ?? "?"}m`;
    }
    if (typeof obj.status === "string" && typeof obj.id === "string") {
      return `Order ${obj.id.slice(0, 8)} • ${obj.status}`;
    }
    return JSON.stringify(obj);
  }
  return String(result);
}

export function ToolCallTrace({ events }: ToolCallTraceProps) {
  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <Wrench className="h-4 w-4 text-amber-400" />
          <h2 className="text-sm font-semibold text-white">MCP Tool Call Trace</h2>
        </div>
        <span className="text-xs text-slate-400">{events.length} call(s)</span>
      </div>

      {events.length === 0 ? (
        <p className="text-xs text-slate-500">
          MCP tool invocations (search, menu, cart, preview, order) will appear here in real time.
        </p>
      ) : (
        <ul className="space-y-2.5 max-h-64 overflow-y-auto pr-1">
          {events.map((ev) => {
            const isError = ev.status === "error";
            return (
              <li
                key={ev.id}
                data-testid={`tool-call-${ev.tool}`}
                className={`rounded-xl border p-3 text-xs ${
                  isError
                    ? "bg-rose-950/30 border-rose-500/40"
                    : "bg-slate-950/70 border-slate-800"
                }`}
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="font-mono font-semibold text-slate-100">{ev.tool}</span>
                  <span
                    className={`inline-flex items-center gap-1 px-2 py-0.5 rounded-full font-medium ${
                      isError
                        ? "bg-rose-500/15 text-rose-300"
                        : "bg-emerald-500/15 text-emerald-300"
                    }`}
                  >
                    {isError ? (
                      <>
                        <AlertTriangle className="h-3 w-3" /> error
                      </>
                    ) : (
                      <>
                        <CheckCircle2 className="h-3 w-3" /> success
                      </>
                    )}
                  </span>
                </div>
                {Object.keys(ev.args).length > 0 && (
                  <p className="mt-1.5 font-mono text-[11px] text-slate-400 break-all">
                    args: {JSON.stringify(ev.args)}
                  </p>
                )}
                <p
                  className={`mt-1 text-[11px] ${
                    isError ? "text-rose-200" : "text-slate-300"
                  }`}
                >
                  {summarizeResult(ev.result)}
                </p>
              </li>
            );
          })}
        </ul>
      )}
    </div>
  );
}
