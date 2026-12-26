import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { App } from "../App";

describe("App end-to-end integration", () => {
  afterEach(() => {
    localStorage.clear();
    vi.unstubAllGlobals();
  });

  it("renders the Twiggy Genie header and main workspace sections", () => {
    render(<App />);
    expect(screen.getByText("Twiggy Genie")).toBeInTheDocument();
    expect(screen.getByLabelText("Chat workspace")).toBeInTheDocument();
    expect(screen.getByLabelText("Commerce sidebar")).toBeInTheDocument();
  });

  it("supports quick demo login, SSE chat streaming, preview, and explicit order placement", async () => {
    const user = userEvent.setup();

    const mockFetch = vi.fn(async (input: RequestInfo | URL) => {
      const url = String(input);
      if (url.endsWith("/api/eval/token")) {
        return new Response(JSON.stringify({ token: "eval-tok-1" }), { status: 200 });
      }
      if (url.endsWith("/api/me")) {
        return new Response(
          JSON.stringify({
            id: "u1",
            email: "eval@twiggy.local",
            profile: {
              user_id: "u1",
              city: "Bengaluru",
              address: null,
              lat: 12.97,
              lng: 77.59,
              diet: "veg",
              allergens: ["peanut"],
              default_budget: 500,
            },
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/api/cart")) {
        return new Response(
          JSON.stringify({
            id: "c1",
            restaurant_id: "R001",
            restaurant_name: "Dosa Hub",
            status: "ACTIVE",
            items: [
              {
                id: "ci1",
                dish_id: "D0001",
                dish_name: "Masala Dosa",
                veg_type: "veg",
                quantity: 1,
                unit_price: 180,
                line_total: 180,
              },
            ],
            subtotal: 180,
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/api/agent/chat/stream")) {
        const sse = [
          'event: tool_call\ndata: {"tool":"add_to_cart","args":{"dish_id":"D0001","quantity":1},"status":"success","result":{"subtotal":180,"items":[{}]}}\n\n',
          'event: message\ndata: {"content":"Added Masala Dosa to your cart."}\n\n',
          'event: done\ndata: {"thread_id":"t1"}\n\n',
        ].join("");
        return new Response(
          new ReadableStream({
            start(c) {
              c.enqueue(new TextEncoder().encode(sse));
              c.close();
            },
          }),
          { status: 200, headers: { "Content-Type": "text/event-stream" } }
        );
      }
      if (url.endsWith("/api/orders/preview")) {
        return new Response(
          JSON.stringify({
            confirmation_id: "conf_xyz",
            expires_at: "2026-12-27T04:00:00Z",
            cart_id: "c1",
            restaurant_id: "R001",
            restaurant_name: "Dosa Hub",
            items: [
              {
                id: "ci1",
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
            eta_minutes: 25,
            requires_reconfirmation: false,
            high_value_threshold_inr: 2000,
            warnings: [],
          }),
          { status: 200 }
        );
      }
      if (url.endsWith("/api/orders")) {
        return new Response(
          JSON.stringify({
            id: "ord-12345678",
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
          }),
          { status: 200 }
        );
      }
      return new Response("Not found", { status: 404 });
    });

    vi.stubGlobal("fetch", mockFetch);

    render(<App />);

    await user.click(screen.getByRole("button", { name: /Start Demo/i }));
    await waitFor(() => expect(screen.getByText("eval@twiggy.local")).toBeInTheDocument());

    const input = screen.getByLabelText("Chat message input");
    await user.type(input, "Add Masala Dosa");
    await user.click(screen.getByLabelText("Send message"));

    await waitFor(() =>
      expect(screen.getByTestId("chat-message-assistant")).toHaveTextContent(
        "Added Masala Dosa to your cart."
      )
    );
    expect(screen.getByTestId("tool-call-add_to_cart")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Preview Order" }));
    await waitFor(() => expect(screen.getByTestId("order-preview-card")).toBeInTheDocument());

    await user.click(screen.getByRole("button", { name: /Confirm & Place Order/i }));
    await waitFor(() => expect(screen.getByTestId("order-status-badge")).toHaveTextContent("PLACED"));
  });
});
