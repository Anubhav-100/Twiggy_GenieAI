import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { ChatPanel } from "../components/ChatPanel";
import type { ChatMessage } from "../types/chat";

describe("ChatPanel", () => {
  it("renders user and assistant messages and submits new messages", async () => {
    const user = userEvent.setup();
    const onSend = vi.fn();
    const messages: ChatMessage[] = [
      { id: "1", role: "user", content: "Find spicy veg dosa", timestamp: "2026-12-27T00:00:00Z" },
      {
        id: "2",
        role: "assistant",
        content: "I found Masala Dosa at Dosa Hub (₹180).",
        timestamp: "2026-12-27T00:00:01Z",
      },
    ];

    render(<ChatPanel messages={messages} isLoading={false} onSendMessage={onSend} />);

    expect(screen.getByTestId("chat-message-user")).toHaveTextContent("Find spicy veg dosa");
    expect(screen.getByTestId("chat-message-assistant")).toHaveTextContent("Masala Dosa");

    const input = screen.getByLabelText("Chat message input");
    await user.type(input, "Add it to cart");
    await user.click(screen.getByLabelText("Send message"));

    expect(onSend).toHaveBeenCalledWith("Add it to cart");
    expect(input).toHaveValue("");
  });

  it("shows loading indicator and disables input while streaming", () => {
    render(<ChatPanel messages={[]} isLoading={true} onSendMessage={vi.fn()} />);
    expect(screen.getByRole("status", { name: "Genie is thinking" })).toBeInTheDocument();
    expect(screen.getByLabelText("Chat message input")).toBeDisabled();
  });
});
