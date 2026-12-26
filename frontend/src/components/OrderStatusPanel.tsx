import { useEffect } from "react";
import { FastForward, PackageCheck, RefreshCw, XCircle } from "lucide-react";
import type { OrderResponse, OrderStatus } from "../types/commerce";

interface OrderStatusPanelProps {
  order: OrderResponse;
  isBusy: boolean;
  pollIntervalMs?: number;
  onRefreshStatus: (orderId: string) => Promise<void> | void;
  onAdvanceOrder?: (orderId: string) => Promise<void> | void;
  onCancelOrder?: (orderId: string) => Promise<void> | void;
}

const LIFECYCLE_STEPS: OrderStatus[] = [
  "PLACED",
  "ACCEPTED",
  "PREPARING",
  "OUT_FOR_DELIVERY",
  "DELIVERED",
];

const TERMINAL_STATUSES: Set<OrderStatus> = new Set(["DELIVERED", "CANCELLED"]);
const CANCELLABLE_STATUSES: Set<OrderStatus> = new Set(["PLACED", "ACCEPTED"]);

export function OrderStatusPanel({
  order,
  isBusy,
  pollIntervalMs = 5000,
  onRefreshStatus,
  onAdvanceOrder,
  onCancelOrder,
}: OrderStatusPanelProps) {
  const isTerminal = TERMINAL_STATUSES.has(order.status);
  const canCancel = CANCELLABLE_STATUSES.has(order.status);
  const currentIdx = LIFECYCLE_STEPS.indexOf(order.status);

  useEffect(() => {
    if (isTerminal || pollIntervalMs <= 0) return;
    const timer = setInterval(() => {
      void onRefreshStatus(order.id);
    }, pollIntervalMs);
    return () => clearInterval(timer);
  }, [order.id, isTerminal, pollIntervalMs, onRefreshStatus]);

  return (
    <div
      data-testid="order-status-panel"
      className="rounded-2xl border border-emerald-500/30 bg-emerald-950/15 p-5 space-y-3"
    >
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-2">
          <PackageCheck className="h-4 w-4 text-emerald-400" />
          <h2 className="text-sm font-semibold text-white">
            Order #{order.id.slice(0, 8)}
          </h2>
          <span
            data-testid="order-status-badge"
            className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${
              order.status === "CANCELLED"
                ? "bg-rose-500/15 text-rose-300"
                : "bg-emerald-500/15 text-emerald-300"
            }`}
          >
            {order.status}
          </span>
        </div>

        <button
          type="button"
          disabled={isBusy}
          onClick={() => onRefreshStatus(order.id)}
          aria-label="Refresh order status"
          className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 transition disabled:opacity-50"
        >
          <RefreshCw className={`h-3 w-3 ${isBusy ? "animate-spin" : ""}`} />
          Track
        </button>
      </div>

      <p className="text-xs text-slate-300">
        {order.restaurant_name || order.restaurant_id} • Total ₹{order.total} • ETA{" "}
        {order.eta_minutes} mins
      </p>

      {order.status !== "CANCELLED" && (
        <div className="grid grid-cols-5 gap-1.5 pt-1">
          {LIFECYCLE_STEPS.map((step, idx) => {
            const reached = currentIdx >= idx;
            return (
              <div key={step} className="text-center">
                <div
                  className={`h-1.5 rounded-full mb-1 ${
                    reached ? "bg-emerald-400" : "bg-slate-800"
                  }`}
                />
                <span
                  className={`text-[10px] block truncate ${
                    reached ? "text-emerald-300 font-medium" : "text-slate-500"
                  }`}
                >
                  {step.replace(/_/g, " ")}
                </span>
              </div>
            );
          })}
        </div>
      )}

      {!isTerminal && (
        <div className="flex flex-wrap items-center justify-end gap-2 pt-1">
          {onAdvanceOrder && (
            <button
              type="button"
              disabled={isBusy}
              onClick={() => onAdvanceOrder(order.id)}
              className="inline-flex items-center gap-1 text-xs px-3 py-1.5 rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition disabled:opacity-50"
            >
              <FastForward className="h-3.5 w-3.5" />
              Advance Status
            </button>
          )}
          {canCancel && onCancelOrder && (
            <button
              type="button"
              disabled={isBusy}
              onClick={() => onCancelOrder(order.id)}
              className="inline-flex items-center gap-1 text-xs px-3 py-1.5 rounded-xl bg-rose-950/60 hover:bg-rose-900/70 text-rose-200 border border-rose-500/40 transition disabled:opacity-50"
            >
              <XCircle className="h-3.5 w-3.5" />
              Cancel Order
            </button>
          )}
        </div>
      )}
    </div>
  );
}
