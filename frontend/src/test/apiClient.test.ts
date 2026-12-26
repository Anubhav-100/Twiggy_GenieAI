import { streamAgentChat } from "../api/client";

describe("streamAgentChat SSE parser", () => {
  it("parses tool_call, state, message, and done SSE events from ReadableStream", async () => {
    const ssePayload = [
      'event: tool_call\ndata: {"tool":"search_restaurants","args":{"city":"Bengaluru"},"status":"success","result":{"total":1}}\n\n',
      'event: state\ndata: {"cart_summary":{"id":"c1","restaurant_id":"R001","restaurant_name":"Dosa Hub","status":"ACTIVE","items":[],"subtotal":0}}\n\n',
      'event: message\ndata: {"content":"Found Dosa Hub!"}\n\n',
      'event: done\ndata: {"thread_id":"thread-abc"}\n\n',
    ].join("");

    const stream = new ReadableStream({
      start(controller) {
        controller.enqueue(new TextEncoder().encode(ssePayload));
        controller.close();
      },
    });

    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(
        new Response(stream, {
          status: 200,
          headers: { "Content-Type": "text/event-stream" },
        })
      )
    );

    const tools: string[] = [];
    const messages: string[] = [];
    let finalThread = "";
    let cartRestaurant: string | null = null;

    await streamAgentChat("tok-123", "Find dosa", null, {
      onToolCall: (e) => tools.push(e.tool),
      onState: (s) => {
        cartRestaurant = s.cart_summary?.restaurant_name ?? null;
      },
      onMessage: (m) => messages.push(m),
      onDone: (tid) => {
        finalThread = tid;
      },
    });

    expect(tools).toEqual(["search_restaurants"]);
    expect(cartRestaurant).toBe("Dosa Hub");
    expect(messages).toEqual(["Found Dosa Hub!"]);
    expect(finalThread).toBe("thread-abc");

    vi.unstubAllGlobals();
  });
});
