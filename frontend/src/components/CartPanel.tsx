import { Minus, Plus, RefreshCw, ShoppingBag, Trash2 } from "lucide-react";
import type { CartResponse } from "../types/commerce";

interface CartPanelProps {
  cart: CartResponse | null;
  isBusy: boolean;
  onRefresh: () => Promise<void> | void;
  onUpdateQuantity: (itemId: string, quantity: number) => Promise<void> | void;
  onRemoveItem: (itemId: string) => Promise<void> | void;
  onPreviewOrder: () => Promise<void> | void;
}

export function CartPanel({
  cart,
  isBusy,
  onRefresh,
  onUpdateQuantity,
  onRemoveItem,
  onPreviewOrder,
}: CartPanelProps) {
  const items = cart?.items ?? [];

  return (
    <div className="rounded-2xl border border-slate-800 bg-slate-900/60 p-5">
      <div className="flex items-center justify-between mb-3">
        <div className="flex items-center gap-2">
          <ShoppingBag className="h-4 w-4 text-amber-400" />
          <h2 className="text-sm font-semibold text-white">Live Cart</h2>
          {cart?.restaurant_name && (
            <span className="text-xs text-slate-400">• {cart.restaurant_name}</span>
          )}
        </div>
        <button
          type="button"
          onClick={() => onRefresh()}
          disabled={isBusy}
          aria-label="Refresh cart"
          className="inline-flex items-center gap-1 text-xs px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-slate-300 border border-slate-700 transition disabled:opacity-50"
        >
          <RefreshCw className={`h-3 w-3 ${isBusy ? "animate-spin" : ""}`} />
          Refresh
        </button>
      </div>

      {items.length === 0 ? (
        <p className="text-xs text-slate-500">
          Your cart is empty. Ask Genie to recommend a dish and add it to your cart.
        </p>
      ) : (
        <div className="space-y-3">
          <ul className="divide-y divide-slate-800/80">
            {items.map((item) => (
              <li key={item.id} className="py-2.5 flex items-center justify-between gap-3 text-xs">
                <div>
                  <p className="font-medium text-slate-100">{item.dish_name}</p>
                  <p className="text-slate-400">
                    ₹{item.unit_price} × {item.quantity} ={" "}
                    <span className="text-slate-200 font-semibold">₹{item.line_total}</span>
                  </p>
                </div>

                <div className="flex items-center gap-1.5">
                  <button
                    type="button"
                    disabled={isBusy}
                    aria-label={`Decrease quantity for ${item.dish_name}`}
                    onClick={() =>
                      item.quantity > 1
                        ? onUpdateQuantity(item.id, item.quantity - 1)
                        : onRemoveItem(item.id)
                    }
                    className="h-6 w-6 rounded-md bg-slate-800 hover:bg-slate-700 flex items-center justify-center text-slate-200"
                  >
                    <Minus className="h-3 w-3" />
                  </button>
                  <span className="w-5 text-center font-mono text-slate-100">{item.quantity}</span>
                  <button
                    type="button"
                    disabled={isBusy}
                    aria-label={`Increase quantity for ${item.dish_name}`}
                    onClick={() => onUpdateQuantity(item.id, item.quantity + 1)}
                    className="h-6 w-6 rounded-md bg-slate-800 hover:bg-slate-700 flex items-center justify-center text-slate-200"
                  >
                    <Plus className="h-3 w-3" />
                  </button>
                  <button
                    type="button"
                    disabled={isBusy}
                    aria-label={`Remove ${item.dish_name}`}
                    onClick={() => onRemoveItem(item.id)}
                    className="h-6 w-6 rounded-md bg-rose-950/50 hover:bg-rose-900/60 flex items-center justify-center text-rose-300 ml-1"
                  >
                    <Trash2 className="h-3 w-3" />
                  </button>
                </div>
              </li>
            ))}
          </ul>

          <div className="pt-3 border-t border-slate-800 flex items-center justify-between">
            <div>
              <span className="text-xs text-slate-400">Subtotal</span>
              <p className="text-base font-bold text-white">₹{cart?.subtotal ?? 0}</p>
            </div>
            <button
              type="button"
              disabled={isBusy}
              onClick={() => onPreviewOrder()}
              className="rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-semibold text-xs px-4 py-2 transition disabled:opacity-50"
            >
              Preview Order
            </button>
          </div>
        </div>
      )}
    </div>
  );
}
