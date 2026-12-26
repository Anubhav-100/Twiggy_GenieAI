import { useState } from "react";
import { AlertTriangle, CheckCircle2, Clock, ShieldAlert, X } from "lucide-react";
import type { OrderPreviewResponse } from "../types/commerce";

interface OrderPreviewCardProps {
  preview: OrderPreviewResponse;
  isBusy: boolean;
  onConfirmOrder: (confirmationId: string, confirmHighValue: boolean) => Promise<void> | void;
  onCancelPreview: () => void;
}

export function OrderPreviewCard({
  preview,
  isBusy,
  onConfirmOrder,
  onCancelPreview,
}: OrderPreviewCardProps) {
  const [highValueChecked, setHighValueChecked] = useState(false);

  const canSubmit =
    !isBusy && (!preview.requires_reconfirmation || highValueChecked);

  return (
    <div
      data-testid="order-preview-card"
      className="rounded-2xl border border-amber-500/40 bg-amber-950/20 p-5 space-y-3"
    >
      <div className="flex items-start justify-between gap-2">
        <div>
          <h2 className="text-sm font-semibold text-amber-200">
            Order Preview — {preview.restaurant_name}
          </h2>
          <p className="text-xs text-slate-400 flex items-center gap-1 mt-0.5">
            <Clock className="h-3.5 w-3.5 text-amber-400" />
            Estimated delivery ETA: <strong className="text-slate-200">{preview.eta_minutes} mins</strong>
          </p>
        </div>
        <button
          type="button"
          onClick={onCancelPreview}
          aria-label="Dismiss order preview"
          className="text-slate-400 hover:text-slate-200 p-1 rounded-lg"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <ul className="space-y-1.5 text-xs border-y border-amber-500/20 py-2.5">
        {preview.items.map((item) => (
          <li key={item.id} className="flex justify-between text-slate-200">
            <span>
              {item.dish_name} × {item.quantity}
            </span>
            <span className="font-mono">₹{item.line_total}</span>
          </li>
        ))}
      </ul>

      <div className="space-y-1 text-xs text-slate-300">
        <div className="flex justify-between">
          <span>Subtotal</span>
          <span>₹{preview.subtotal}</span>
        </div>
        {preview.delivery_fee > 0 && (
          <div className="flex justify-between">
            <span>Delivery fee</span>
            <span>₹{preview.delivery_fee}</span>
          </div>
        )}
        {preview.tax > 0 && (
          <div className="flex justify-between">
            <span>Tax</span>
            <span>₹{preview.tax}</span>
          </div>
        )}
        <div className="flex justify-between text-sm font-bold text-white pt-1">
          <span>Total</span>
          <span>₹{preview.total}</span>
        </div>
      </div>

      {preview.warnings.length > 0 && (
        <div className="rounded-xl bg-amber-500/10 border border-amber-500/30 p-2.5 text-xs text-amber-200 space-y-1">
          {preview.warnings.map((w) => (
            <p key={w} className="flex items-start gap-1.5">
              <AlertTriangle className="h-3.5 w-3.5 shrink-0 mt-0.5 text-amber-400" />
              <span>{w}</span>
            </p>
          ))}
        </div>
      )}

      {preview.requires_reconfirmation && (
        <label className="flex items-start gap-2 rounded-xl bg-rose-950/30 border border-rose-500/40 p-3 text-xs text-rose-200 cursor-pointer">
          <input
            type="checkbox"
            checked={highValueChecked}
            onChange={(e) => setHighValueChecked(e.target.checked)}
            className="mt-0.5 accent-amber-500"
          />
          <span className="flex items-center gap-1.5">
            <ShieldAlert className="h-4 w-4 shrink-0 text-rose-400" />
            I explicitly re-confirm placing this order above ₹{preview.high_value_threshold_inr}.
          </span>
        </label>
      )}

      <div className="flex items-center justify-end gap-2 pt-1">
        <button
          type="button"
          onClick={onCancelPreview}
          disabled={isBusy}
          className="rounded-xl bg-slate-800 hover:bg-slate-700 text-slate-200 text-xs font-medium px-3.5 py-2 transition"
        >
          Cancel
        </button>
        <button
          type="button"
          disabled={!canSubmit}
          onClick={() => onConfirmOrder(preview.confirmation_id, highValueChecked)}
          className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-500 hover:bg-emerald-400 text-slate-950 text-xs font-semibold px-4 py-2 transition disabled:opacity-40 disabled:cursor-not-allowed"
        >
          <CheckCircle2 className="h-4 w-4" />
          Confirm &amp; Place Order
        </button>
      </div>
    </div>
  );
}
