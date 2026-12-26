import { render, screen } from "@testing-library/react";
import { ToolCallTrace } from "../components/ToolCallTrace";

describe("ToolCallTrace", () => {
  it("renders empty state when no tool calls exist", () => {
    render(<ToolCallTrace events={[]} />);
    expect(screen.getByText(/MCP tool invocations/i)).toBeInTheDocument();
  });

  it("renders successful and failed tool calls with readable summaries", () => {
    render(
      <ToolCallTrace
        events={[
          {
            id: "1",
            tool: "search_restaurants",
            args: { city: "Bengaluru" },
            status: "success",
            result: { total: 3, restaurants: [{}, {}, {}] },
          },
          {
            id: "2",
            tool: "add_to_cart",
            args: { dish_id: "D0002", quantity: 1 },
            status: "error",
            result: { error: true, detail: "Dish contains peanut allergen." },
          },
        ]}
      />
    );

    expect(screen.getByTestId("tool-call-search_restaurants")).toHaveTextContent(
      "Found 3 restaurant(s)"
    );
    expect(screen.getByTestId("tool-call-add_to_cart")).toHaveTextContent(
      "Dish contains peanut allergen."
    );
  });
});
