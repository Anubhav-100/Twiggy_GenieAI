import { useEffect, useRef, useState, type FormEvent } from "react";
import { Loader2, Send, Sparkles } from "lucide-react";
import type { ChatMessage } from "../types/chat";
import { ChatMessageBubble } from "./ChatMessageBubble";

interface ChatPanelProps {
  messages: ChatMessage[];
  isLoading: boolean;
  disabled?: boolean;
  onSendMessage: (text: string) => Promise<void> | void;
}

const SAMPLE_PROMPTS = [
  "Order something spicy under ₹300 that arrives in 30 minutes",
  "Show me veg South Indian restaurants",
  "What's in my cart?",
];

export function ChatPanel({
  messages,
  isLoading,
  disabled = false,
  onSendMessage,
}: ChatPanelProps) {
  const [input, setInput] = useState("");
  const endRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    endRef.current?.scrollIntoView?.({ behavior: "smooth" });
  }, [messages, isLoading]);

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isLoading || disabled) return;
    setInput("");
    await onSendMessage(trimmed);
  };

  return (
    <section
      aria-label="Chat workspace"
      className="lg:col-span-7 rounded-2xl border border-slate-800 bg-slate-900/60 flex flex-col h-[76vh] min-h-[520px]"
    >
      <div className="px-5 py-3.5 border-b border-slate-800 flex items-center justify-between">
        <div>
          <h2 className="text-sm font-semibold text-white">Genie Chat</h2>
          <p className="text-xs text-slate-400">
            Natural-language food ordering with live MCP tool execution
          </p>
        </div>
        {isLoading && (
          <span
            role="status"
            aria-label="Genie is thinking"
            className="inline-flex items-center gap-1.5 text-xs text-amber-300 bg-amber-500/10 border border-amber-500/30 px-2.5 py-1 rounded-full"
          >
            <Loader2 className="h-3.5 w-3.5 animate-spin" />
            Thinking...
          </span>
        )}
      </div>

      <div className="flex-1 overflow-y-auto p-5 space-y-4">
        {messages.length === 0 ? (
          <div className="h-full flex flex-col items-center justify-center text-center px-4">
            <div className="h-11 w-11 rounded-2xl bg-amber-500/15 border border-amber-400/30 flex items-center justify-center text-amber-400 mb-3">
              <Sparkles className="h-5 w-5" />
            </div>
            <p className="text-sm font-medium text-slate-200">Ask Genie to order for you</p>
            <p className="text-xs text-slate-400 mt-1 max-w-md">
              Genie respects your diet, allergens, budget, and delivery ETA, and always asks for
              explicit confirmation before placing an order.
            </p>
            <div className="mt-4 flex flex-wrap gap-2 justify-center">
              {SAMPLE_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  type="button"
                  disabled={disabled || isLoading}
                  onClick={() => onSendMessage(prompt)}
                  className="text-xs px-3 py-1.5 rounded-full bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition disabled:opacity-50"
                >
                  {prompt}
                </button>
              ))}
            </div>
          </div>
        ) : (
          messages.map((msg) => <ChatMessageBubble key={msg.id} message={msg} />)
        )}
        <div ref={endRef} />
      </div>

      <form onSubmit={handleSubmit} className="p-4 border-t border-slate-800 flex gap-2.5">
        <input
          type="text"
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={
            disabled
              ? "Sign in or generate an eval token to chat with Genie..."
              : "Ask Genie to find dishes, edit your cart, or track an order..."
          }
          disabled={disabled || isLoading}
          aria-label="Chat message input"
          className="flex-1 rounded-xl bg-slate-950 border border-slate-700 px-3.5 py-2.5 text-sm text-slate-100 placeholder:text-slate-500 focus:outline-none focus:ring-2 focus:ring-amber-500/50 disabled:opacity-50"
        />
        <button
          type="submit"
          disabled={disabled || isLoading || !input.trim()}
          aria-label="Send message"
          className="inline-flex items-center gap-1.5 rounded-xl bg-amber-500 hover:bg-amber-400 text-slate-950 font-semibold text-sm px-4 py-2.5 transition disabled:opacity-40 disabled:cursor-not-allowed"
        >
          <Send className="h-4 w-4" />
          Send
        </button>
      </form>
    </section>
  );
}
