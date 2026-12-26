import { FRONTEND_CONFIG } from "../config";
import type {
  AuthResponse,
  CartResponse,
  DietType,
  OrderPreviewResponse,
  OrderResponse,
  ToolCallEvent,
  UserResponse,
} from "../types/commerce";

async function parseJsonOrThrow<T>(res: Response): Promise<T> {
  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const body = await res.json();
      if (body?.detail) {
        detail = typeof body.detail === "string" ? body.detail : JSON.stringify(body.detail);
      }
    } catch {
      const text = await res.text().catch(() => "");
      if (text) detail = text;
    }
    throw new Error(detail);
  }
  return (await res.json()) as T;
}

function authHeaders(token: string): HeadersInit {
  return {
    Authorization: `Bearer ${token}`,
    "Content-Type": "application/json",
  };
}

export async function loginUser(email: string, password: string): Promise<AuthResponse> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
  return parseJsonOrThrow<AuthResponse>(res);
}

export async function signupUser(payload: {
  email: string;
  password: string;
  city?: string;
  diet: DietType;
  allergens: string[];
  default_budget?: number;
}): Promise<AuthResponse> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/auth/signup`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(payload),
  });
  return parseJsonOrThrow<AuthResponse>(res);
}

export async function createEvalToken(profile: {
  diet: DietType;
  allergens: string[];
  city: string;
  budget?: number;
}): Promise<string> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/eval/token`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ profile }),
  });
  const data = await parseJsonOrThrow<{ token: string }>(res);
  return data.token;
}

export async function fetchMe(token: string): Promise<UserResponse> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/me`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return parseJsonOrThrow<UserResponse>(res);
}

export async function fetchCart(token: string): Promise<CartResponse> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/cart`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return parseJsonOrThrow<CartResponse>(res);
}

export async function updateCartItemQuantity(
  token: string,
  itemId: string,
  quantity: number
): Promise<CartResponse> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/cart/items/${itemId}`, {
    method: "PATCH",
    headers: authHeaders(token),
    body: JSON.stringify({ quantity }),
  });
  return parseJsonOrThrow<CartResponse>(res);
}

export async function removeCartItem(token: string, itemId: string): Promise<CartResponse> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/cart/items/${itemId}`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${token}` },
  });
  return parseJsonOrThrow<CartResponse>(res);
}

export async function clearCart(token: string): Promise<CartResponse> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/cart`, {
    method: "DELETE",
    headers: { Authorization: `Bearer ${token}` },
  });
  return parseJsonOrThrow<CartResponse>(res);
}

export async function previewOrder(token: string): Promise<OrderPreviewResponse> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/orders/preview`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  return parseJsonOrThrow<OrderPreviewResponse>(res);
}

export async function placeOrder(
  token: string,
  confirmationId: string,
  confirmHighValue = false
): Promise<OrderResponse> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/orders`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify({
      confirmation_id: confirmationId,
      confirm_high_value: confirmHighValue,
    }),
  });
  return parseJsonOrThrow<OrderResponse>(res);
}

export async function fetchOrder(token: string, orderId: string): Promise<OrderResponse> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/orders/${orderId}`, {
    headers: { Authorization: `Bearer ${token}` },
  });
  return parseJsonOrThrow<OrderResponse>(res);
}

export async function cancelOrder(token: string, orderId: string): Promise<OrderResponse> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/orders/${orderId}/cancel`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  return parseJsonOrThrow<OrderResponse>(res);
}

export async function advanceOrder(token: string, orderId: string): Promise<OrderResponse> {
  const res = await fetch(`${FRONTEND_CONFIG.commerceApiUrl}/api/orders/${orderId}/advance`, {
    method: "POST",
    headers: { Authorization: `Bearer ${token}` },
  });
  return parseJsonOrThrow<OrderResponse>(res);
}

export interface StreamAgentHandlers {
  onToolCall?: (event: ToolCallEvent) => void;
  onState?: (state: {
    cart_summary?: CartResponse | null;
    pending_preview?: OrderPreviewResponse | null;
    active_order?: OrderResponse | null;
  }) => void;
  onMessage?: (content: string) => void;
  onDone?: (threadId: string) => void;
  onError?: (detail: string) => void;
}

export async function streamAgentChat(
  token: string,
  message: string,
  threadId: string | null,
  handlers: StreamAgentHandlers
): Promise<void> {
  const res = await fetch(`${FRONTEND_CONFIG.agentApiUrl}/api/agent/chat/stream`, {
    method: "POST",
    headers: authHeaders(token),
    body: JSON.stringify({ message, thread_id: threadId }),
  });

  if (!res.ok || !res.body) {
    await parseJsonOrThrow(res);
    throw new Error("Streaming response body unavailable.");
  }

  const reader = res.body.getReader();
  const decoder = new TextDecoder("utf-8");
  let buffer = "";

  const processBlock = (block: string) => {
    let eventName = "";
    let dataLine = "";
    for (const rawLine of block.split(/\r?\n/)) {
      if (rawLine.startsWith("event: ")) {
        eventName = rawLine.slice(7).trim();
      } else if (rawLine.startsWith("data: ")) {
        dataLine += rawLine.slice(6).trim();
      }
    }
    if (!eventName || !dataLine) return;

    const payload = JSON.parse(dataLine);
    if (eventName === "tool_call") {
      handlers.onToolCall?.({
        id: `${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
        tool: payload.tool,
        args: payload.args ?? {},
        status: payload.status === "error" ? "error" : "success",
        result: payload.result,
      });
    } else if (eventName === "state") {
      handlers.onState?.(payload);
    } else if (eventName === "message") {
      handlers.onMessage?.(String(payload.content ?? ""));
    } else if (eventName === "done") {
      handlers.onDone?.(String(payload.thread_id ?? ""));
    } else if (eventName === "error") {
      handlers.onError?.(String(payload.detail ?? "Unknown streaming error"));
    }
  };

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const parts = buffer.split(/\r?\n\r?\n/);
    buffer = parts.pop() ?? "";
    for (const block of parts) {
      if (block.trim()) processBlock(block);
    }
  }
  if (buffer.trim()) {
    processBlock(buffer);
  }
}
