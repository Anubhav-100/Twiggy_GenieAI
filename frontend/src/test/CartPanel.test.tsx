import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { CartPanel } from "../components/CartPanel";
import type { CartResponse } from "../types/commerce";

describe("CartPanel", () => {
  it("renders empty state when cart has no items", () => {
    render(
      <CartPanel
        cart={null}
        isBusy={false}
        onRefresh={vi.fn()}
        onUpdateQuantity={vi.fn()}
        onRemoveItem={vi.fn()}
        onPreviewOrder={vi.fn()}
      />
    );
    expect(screen.getByText(/Your cart is empty/i)).toBeInTheDocument();
  });

  it("displays cart items, quantities, prices, subtotal, and triggers sync actions", async () => {
    const user = userEvent.setup();
    const onRefresh = vi.fn();
    const onUpdateQuantity = vi.fn();
    const onPreviewOrder = vi.fn();

    const cart: CartResponse = {
      id: "cart-1",
      restaurant_id: "R001",
      restaurant_name: "Dosa Hub",
      status: "ACTIVE",
      items: [
        {
          id: "item-1",
          dish_id: "D0001",
          dish_name: "Masala Dosa",
          veg_type: "veg",
          quantity: 2,
          unit_price: 180,
          line_total: 360,
        },
      ],
      subtotal: 360,
    };

    render(
      <CartPanel
        cart={cart}
        isBusy={false}
        onRefresh={onRefresh}
        onUpdateQuantity={onUpdateQuantity}
        onRemoveItem={vi.fn()}
        onPreviewOrder={onPreviewOrder}
      />
    );

    expect(screen.getByText(/Dosa Hub/)).toBeInTheDocument();
    expect(screen.getByText("Masala Dosa")).toBeInTheDocument();
    expect(screen.getAllByText("₹360")).toHaveLength(2);

    await user.click(screen.getByLabelText("Increase quantity for Masala Dosa"));
    expect(onUpdateQuantity).toHaveBeenCalledWith("item-1", 3);

    await user.click(screen.getByLabelText("Refresh cart"));
    expect(onRefresh).toHaveBeenCalled();

    await user.click(screen.getByRole("button", { name: "Preview Order" }));
    expect(onPreviewOrder).toHaveBeenCalled();
  });
});
