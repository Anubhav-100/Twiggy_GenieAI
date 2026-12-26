import { render, screen } from "@testing-library/react";
import { App } from "../App";

describe("App layout", () => {
  it("renders the Twiggy Genie header and main workspace sections", () => {
    render(<App />);
    expect(screen.getByText("Twiggy Genie")).toBeInTheDocument();
    expect(screen.getByLabelText("Chat workspace")).toBeInTheDocument();
    expect(screen.getByLabelText("Commerce sidebar")).toBeInTheDocument();
  });
});
