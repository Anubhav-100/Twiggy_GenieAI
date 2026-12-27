import { Bot, User } from "lucide-react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";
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
        className={`max-w-[85%] rounded-2xl px-4 py-2.5 text-sm leading-relaxed ${
          isUser
            ? "bg-indigo-600 text-white rounded-tr-sm whitespace-pre-wrap"
            : "bg-slate-800/90 text-slate-100 border border-slate-700/70 rounded-tl-sm"
        }`}
      >
        {isUser ? (
          message.content
        ) : (
          <div className="space-y-2 break-words">
            <ReactMarkdown
              remarkPlugins={[remarkGfm]}
              components={{
                p: ({ children }) => <p className="leading-relaxed">{children}</p>,
                strong: ({ children }) => (
                  <strong className="font-semibold text-white">{children}</strong>
                ),
                ul: ({ children }) => <ul className="list-disc pl-5 space-y-1">{children}</ul>,
                ol: ({ children }) => <ol className="list-decimal pl-5 space-y-1">{children}</ol>,
                code: ({ children }) => (
                  <code className="rounded bg-slate-900/90 px-1.5 py-0.5 font-mono text-xs text-amber-300">
                    {children}
                  </code>
                ),
                table: ({ children }) => (
                  <div className="overflow-x-auto my-2 rounded-xl border border-slate-700/80">
                    <table className="min-w-full text-xs text-left border-collapse">
                      {children}
                    </table>
                  </div>
                ),
                thead: ({ children }) => (
                  <thead className="bg-slate-900/90 text-slate-200 border-b border-slate-700">
                    {children}
                  </thead>
                ),
                th: ({ children }) => <th className="px-3 py-2 font-semibold">{children}</th>,
                td: ({ children }) => (
                  <td className="px-3 py-2 border-t border-slate-700/60 text-slate-200">
                    {children}
                  </td>
                ),
              }}
            >
              {message.content}
            </ReactMarkdown>
          </div>
        )}
        {message.isStreaming && (
          <span className="inline-block w-1.5 h-4 ml-1 align-middle bg-amber-400 animate-pulse" />
        )}
      </div>
    </div>
  );
}
