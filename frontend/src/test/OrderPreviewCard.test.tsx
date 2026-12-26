import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { OrderPreviewCard } from "../components/OrderPreviewCard";
import type { OrderPreviewResponse } from "../types/commerce";

const basePreview: OrderPreviewResponse = {
  confirmation_id: "conf_abc123",
  expires_at: "2026-12-27T04:00:00Z",
  cart_id: "cart-1",
  restaurant_id: "R001",
  restaurant_name: "Dosa Hub",
  items: [
    {
      id: "i1",
      dish_id: "D0001",
      dish_name: "Masala Dosa",
      veg_type: "veg",
      quantity: 1,
      unit_price: 180,
      line_total: 180,
    },
  ],
  subtotal: 180,
  delivery_fee: 0,
  tax: 0,
  total: 180,
  eta_minutes: 24,
  requires_reconfirmation: false,
  high_value_threshold_inr: 2000,
  warnings: [],
};

describe("OrderPreviewCard", () => {
  it("displays preview details and triggers explicit confirmation", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();

    render(
      <OrderPreviewCard
        preview={basePreview}
        isBusy={false}
        onConfirmOrder={onConfirm}
        onCancelPreview={vi.fn()}
      />
    );

    expect(screen.getByText(/Dosa Hub/)).toBeInTheDocument();
    expect(screen.getByText(/24 mins/)).toBeInTheDocument();

    const confirmBtn = screen.getByRole("button", { name: /Confirm & Place Order/i });
    expect(confirmBtn).toBeEnabled();
    await user.click(confirmBtn);

    expect(onConfirm).toHaveBeenCalledWith("conf_abc123", false);
  });

  it("requires explicit high-value reconfirmation checkbox above ₹2,000", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();

    render(
      <OrderPreviewCard
        preview={{
          ...basePreview,
          subtotal: 2200,
          total: 2200,
          requires_reconfirmation: true,
          warnings: ["Order total (₹2200) exceeds ₹2000."],
        }}
        isBusy={false}
        onConfirmOrder={onConfirm}
        onCancelPreview={vi.fn()}
      />
    );

    const confirmBtn = screen.getByRole("button", { name: /Confirm & Place Order/i });
    expect(confirmBtn).toBeDisabled();

    await user.click(screen.getByRole("checkbox"));
    expect(confirmBtn).toBeEnabled();
    await user.click(confirmBtn);

    expect(onConfirm).toHaveBeenCalledWith("conf_abc123", true);
  });
});
