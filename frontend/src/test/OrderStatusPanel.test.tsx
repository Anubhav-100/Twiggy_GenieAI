import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { OrderStatusPanel } from "../components/OrderStatusPanel";
import type { OrderResponse } from "../types/commerce";

const baseOrder: OrderResponse = {
  id: "12345678-abcd-efgh-ijkl-123456789012",
  restaurant_id: "R001",
  restaurant_name: "Dosa Hub",
  status: "PLACED",
  subtotal: 180,
  delivery_fee: 0,
  tax: 0,
  total: 180,
  delivery_address: null,
  eta_minutes: 25,
  created_at: "2026-12-27T00:00:00Z",
  updated_at: "2026-12-27T00:00:00Z",
  items: [],
};

describe("OrderStatusPanel", () => {
  it("renders status, cancellable controls in PLACED, and hides cancel in PREPARING", async () => {
    const user = userEvent.setup();
    const onCancel = vi.fn();

    const { rerender } = render(
      <OrderStatusPanel
        order={baseOrder}
        isBusy={false}
        pollIntervalMs={0}
        onRefreshStatus={vi.fn()}
        onCancelOrder={onCancel}
      />
    );

    expect(screen.getByTestId("order-status-badge")).toHaveTextContent("PLACED");
    const cancelBtn = screen.getByRole("button", { name: /Cancel Order/i });
    await user.click(cancelBtn);
    expect(onCancel).toHaveBeenCalledWith(baseOrder.id);

    rerender(
      <OrderStatusPanel
        order={{ ...baseOrder, status: "PREPARING" }}
        isBusy={false}
        pollIntervalMs={0}
        onRefreshStatus={vi.fn()}
        onCancelOrder={onCancel}
      />
    );
    expect(screen.queryByRole("button", { name: /Cancel Order/i })).not.toBeInTheDocument();
  });

  it("polls for async order status updates on interval", () => {
    vi.useFakeTimers();
    const onRefresh = vi.fn();

    render(
      <OrderStatusPanel
        order={baseOrder}
        isBusy={false}
        pollIntervalMs={3000}
        onRefreshStatus={onRefresh}
      />
    );

    vi.advanceTimersByTime(6500);
    expect(onRefresh).toHaveBeenCalledTimes(2);
    expect(onRefresh).toHaveBeenCalledWith(baseOrder.id);

    vi.useRealTimers();
  });
});
