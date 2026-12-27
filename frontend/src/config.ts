const sameOrigin = import.meta.env.VITE_SAME_ORIGIN === "true";

export const FRONTEND_CONFIG = {
  commerceApiUrl: sameOrigin
    ? ""
    : (import.meta.env.VITE_COMMERCE_API_URL || "http://127.0.0.1:8000").replace(/\/$/, ""),
  agentApiUrl: sameOrigin
    ? ""
    : (import.meta.env.VITE_AGENT_API_URL || "http://127.0.0.1:8002").replace(/\/$/, ""),
} as const;
