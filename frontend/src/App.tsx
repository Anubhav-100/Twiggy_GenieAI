import { useCallback, useEffect, useState } from "react";
import { AlertCircle, UtensilsCrossed, X } from "lucide-react";
import {
  advanceOrder,
  cancelOrder,
  createEvalToken,
  fetchCart,
  fetchMe,
  fetchOrder,
  loginUser,
  placeOrder,
  previewOrder,
  removeCartItem,
  signupUser,
  streamAgentChat,
  updateCartItemQuantity,
} from "./api/client";
import { AuthBar } from "./components/AuthBar";
import { CartPanel } from "./components/CartPanel";
import { ChatPanel } from "./components/ChatPanel";
import { OrderPreviewCard } from "./components/OrderPreviewCard";
import { OrderStatusPanel } from "./components/OrderStatusPanel";
import { ToolCallTrace } from "./components/ToolCallTrace";
import type { ChatMessage } from "./types/chat";
import type {
  CartResponse,
  DietType,
  OrderPreviewResponse,
  OrderResponse,
  ToolCallEvent,
  UserResponse,
} from "./types/commerce";

const TOKEN_STORAGE_KEY = "twiggy_genie_token";

export function App() {
  const [token, setToken] = useState<string | null>(() => {
    try {
      return localStorage.getItem(TOKEN_STORAGE_KEY);
    } catch {
      return null;
    }
  });
  const [user, setUser] = useState<UserResponse | null>(null);
  const [threadId, setThreadId] = useState<string | null>(null);
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [toolEvents, setToolEvents] = useState<ToolCallEvent[]>([]);
  const [cart, setCart] = useState<CartResponse | null>(null);
  const [preview, setPreview] = useState<OrderPreviewResponse | null>(null);
  const [activeOrder, setActiveOrder] = useState<OrderResponse | null>(null);
  const [isStreaming, setIsStreaming] = useState(false);
  const [isBusy, setIsBusy] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const persistToken = useCallback((nextToken: string | null) => {
    setToken(nextToken);
    try {
      if (nextToken) {
        localStorage.setItem(TOKEN_STORAGE_KEY, nextToken);
      } else {
        localStorage.removeItem(TOKEN_STORAGE_KEY);
      }
    } catch {
      // Ignore storage errors in restricted contexts
    }
  }, []);

  const hydrateSession = useCallback(
    async (bearer: string) => {
      try {
        const [me, activeCart] = await Promise.all([fetchMe(bearer), fetchCart(bearer)]);
        setUser(me);
        setCart(activeCart);
      } catch (err) {
        persistToken(null);
        setUser(null);
        setCart(null);
        setErrorMsg(err instanceof Error ? err.message : "Failed to restore session.");
      }
    },
    [persistToken]
  );

  useEffect(() => {
    if (token && !user) {
      void hydrateSession(token);
    }
  }, [token, user, hydrateSession]);

  const handleLogin = async (email: string, password: string) => {
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const auth = await loginUser(email, password);
      persistToken(auth.token);
      setUser(auth.user);
      setCart(await fetchCart(auth.token));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Login failed.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleSignup = async (payload: {
    email: string;
    password: string;
    city: string;
    diet: DietType;
    allergens: string[];
    default_budget?: number;
  }) => {
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const auth = await signupUser(payload);
      persistToken(auth.token);
      setUser(auth.user);
      setCart(await fetchCart(auth.token));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Signup failed.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleQuickEvalSession = async (profile: {
    diet: DietType;
    allergens: string[];
    city: string;
    budget?: number;
  }) => {
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const nextToken = await createEvalToken(profile);
      persistToken(nextToken);
      await hydrateSession(nextToken);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Could not start demo session.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleLogout = () => {
    persistToken(null);
    setUser(null);
    setThreadId(null);
    setMessages([]);
    setToolEvents([]);
    setCart(null);
    setPreview(null);
    setActiveOrder(null);
    setErrorMsg(null);
  };

  const handleSendMessage = async (text: string) => {
    if (!token) {
      setErrorMsg("Please sign in or start a demo session first.");
      return;
    }

    setErrorMsg(null);
    const userMsg: ChatMessage = {
      id: `user-${Date.now()}`,
      role: "user",
      content: text,
      timestamp: new Date().toISOString(),
    };
    setMessages((prev) => [...prev, userMsg]);
    setIsStreaming(true);

    try {
      await streamAgentChat(token, text, threadId, {
        onToolCall: (ev) => {
          setToolEvents((prev) => [...prev, ev]);
        },
        onState: (state) => {
          if (state.cart_summary !== undefined) setCart(state.cart_summary);
          if (state.pending_preview !== undefined) setPreview(state.pending_preview);
          if (state.active_order !== undefined) setActiveOrder(state.active_order);
        },
        onMessage: (content) => {
          setMessages((prev) => [
            ...prev,
            {
              id: `assistant-${Date.now()}-${Math.random().toString(36).slice(2, 6)}`,
              role: "assistant",
              content,
              timestamp: new Date().toISOString(),
            },
          ]);
        },
        onDone: (nextThreadId) => {
          if (nextThreadId) setThreadId(nextThreadId);
        },
        onError: (detail) => {
          setErrorMsg(detail);
        },
      });
      setCart(await fetchCart(token));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to stream response from Genie.");
    } finally {
      setIsStreaming(false);
    }
  };

  const handleRefreshCart = useCallback(async () => {
    if (!token) return;
    setIsBusy(true);
    try {
      setCart(await fetchCart(token));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to refresh cart.");
    } finally {
      setIsBusy(false);
    }
  }, [token]);

  const handleUpdateQuantity = async (itemId: string, quantity: number) => {
    if (!token) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      setCart(await updateCartItemQuantity(token, itemId, quantity));
      setPreview(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to update quantity.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleRemoveItem = async (itemId: string) => {
    if (!token) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      setCart(await removeCartItem(token, itemId));
      setPreview(null);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to remove item.");
    } finally {
      setIsBusy(false);
    }
  };

  const handlePreviewOrder = async () => {
    if (!token) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      setPreview(await previewOrder(token));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to preview order.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleConfirmOrder = async (confirmationId: string, confirmHighValue: boolean) => {
    if (!token) return;
    setIsBusy(true);
    setErrorMsg(null);
    try {
      const order = await placeOrder(token, confirmationId, confirmHighValue);
      setActiveOrder(order);
      setPreview(null);
      setCart(await fetchCart(token));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to place order.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleRefreshOrderStatus = useCallback(
    async (orderId: string) => {
      if (!token) return;
      try {
        setActiveOrder(await fetchOrder(token, orderId));
      } catch (err) {
        setErrorMsg(err instanceof Error ? err.message : "Failed to track order.");
      }
    },
    [token]
  );

  const handleAdvanceOrder = async (orderId: string) => {
    if (!token) return;
    setIsBusy(true);
    try {
      setActiveOrder(await advanceOrder(token, orderId));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to advance order.");
    } finally {
      setIsBusy(false);
    }
  };

  const handleCancelOrder = async (orderId: string) => {
    if (!token) return;
    setIsBusy(true);
    try {
      setActiveOrder(await cancelOrder(token, orderId));
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : "Failed to cancel order.");
    } finally {
      setIsBusy(false);
    }
  };

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 flex flex-col">
      <header className="border-b border-slate-800 bg-slate-900/80 backdrop-blur px-4 md:px-6 py-3.5 flex flex-wrap items-center justify-between gap-4">
        <div className="flex items-center gap-3">
          <div className="h-9 w-9 rounded-xl bg-amber-500/20 border border-amber-400/40 flex items-center justify-center text-amber-400">
            <UtensilsCrossed className="h-5 w-5" />
          </div>
          <div>
            <h1 className="text-lg font-semibold tracking-tight text-white">Twiggy Genie</h1>
            <p className="text-xs text-slate-400">MCP-powered food ordering assistant</p>
          </div>
        </div>

        <AuthBar
          user={user}
          isBusy={isBusy}
          onLogin={handleLogin}
          onSignup={handleSignup}
          onQuickEvalSession={handleQuickEvalSession}
          onLogout={handleLogout}
        />
      </header>

      {errorMsg && (
        <div
          role="alert"
          className="max-w-7xl w-full mx-auto px-4 md:px-6 pt-4"
        >
          <div className="rounded-xl border border-rose-500/40 bg-rose-950/40 px-4 py-2.5 text-xs text-rose-200 flex items-center justify-between gap-3">
            <span className="flex items-center gap-2">
              <AlertCircle className="h-4 w-4 text-rose-400 shrink-0" />
              {errorMsg}
            </span>
            <button
              type="button"
              onClick={() => setErrorMsg(null)}
              aria-label="Dismiss error"
              className="text-rose-300 hover:text-white"
            >
              <X className="h-4 w-4" />
            </button>
          </div>
        </div>
      )}

      <main className="flex-1 max-w-7xl w-full mx-auto p-4 md:p-6 grid grid-cols-1 lg:grid-cols-12 gap-6">
        <ChatPanel
          messages={messages}
          isLoading={isStreaming}
          disabled={!token}
          onSendMessage={handleSendMessage}
        />

        <aside aria-label="Commerce sidebar" className="lg:col-span-5 space-y-5">
          <CartPanel
            cart={cart}
            isBusy={isBusy}
            onRefresh={handleRefreshCart}
            onUpdateQuantity={handleUpdateQuantity}
            onRemoveItem={handleRemoveItem}
            onPreviewOrder={handlePreviewOrder}
          />

          {preview && (
            <OrderPreviewCard
              preview={preview}
              isBusy={isBusy}
              onConfirmOrder={handleConfirmOrder}
              onCancelPreview={() => setPreview(null)}
            />
          )}

          {activeOrder && (
            <OrderStatusPanel
              order={activeOrder}
              isBusy={isBusy}
              onRefreshStatus={handleRefreshOrderStatus}
              onAdvanceOrder={handleAdvanceOrder}
              onCancelOrder={handleCancelOrder}
            />
          )}

          <ToolCallTrace events={toolEvents} />
        </aside>
      </main>
    </div>
  );
}

export default App;
