import { Bot, User } from "lucide-react";
import type { ChatMessage } from "../types/chat";

interface ChatMessageBubbleProps {
  message: ChatMessage;
}

export function ChatMessageBubble({ message }: ChatMessageBubbleProps) {
  const isUser = message.role === "user";

  return (
    <div
      data-testid={`chat-message-${message.role}`}
      className={`flex items-start gap-3 ${isUser ? "flex-row-reverse" : "flex-row"}`}
    >
      <div
        className={`h-8 w-8 shrink-0 rounded-full flex items-center justify-center border ${
          isUser
            ? "bg-indigo-500/20 border-indigo-400/40 text-indigo-300"
            : "bg-amber-500/20 border-amber-400/40 text-amber-300"
        }`}
      >
        {isUser ? <User className="h-4 w-4" /> : <Bot className="h-4 w-4" />}
      </div>

      <div
        className={`max-w-[80%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed whitespace-pre-wrap ${
          isUser
            ? "bg-indigo-600 text-white rounded-tr-sm"
            : "bg-slate-800/90 text-slate-100 border border-slate-700/70 rounded-tl-sm"
        }`}
      >
        {message.content}
        {message.isStreaming && (
          <span className="inline-block w-1.5 h-4 ml-1 align-middle bg-amber-400 animate-pulse" />
        )}
      </div>
    </div>
  );
}
