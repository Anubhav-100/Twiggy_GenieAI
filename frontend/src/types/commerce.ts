export type DietType = "veg" | "jain" | "eggetarian" | "nonveg";

export interface UserProfile {
  user_id: string;
  city: string | null;
  address: string | null;
  lat: number | null;
  lng: number | null;
  diet: DietType;
  allergens: string[];
  default_budget: number | null;
}

export interface UserResponse {
  id: string;
  email: string;
  profile: UserProfile | null;
}

export interface AuthResponse {
  token: string;
  token_type: string;
  user: UserResponse;
}

export interface CartItem {
  id: string;
  dish_id: string;
  dish_name: string;
  veg_type: string;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface CartResponse {
  id: string;
  restaurant_id: string | null;
  restaurant_name: string | null;
  status: string;
  items: CartItem[];
  subtotal: number;
}

export interface OrderPreviewResponse {
  confirmation_id: string;
  expires_at: string;
  cart_id: string;
  restaurant_id: string;
  restaurant_name: string;
  items: CartItem[];
  subtotal: number;
  delivery_fee: number;
  tax: number;
  total: number;
  eta_minutes: number;
  requires_reconfirmation: boolean;
  high_value_threshold_inr: number;
  warnings: string[];
}

export interface OrderItem {
  id: string;
  dish_id: string;
  dish_name: string;
  unit_price: number;
  quantity: number;
  line_total: number;
}

export type OrderStatus =
  | "PLACED"
  | "ACCEPTED"
  | "PREPARING"
  | "OUT_FOR_DELIVERY"
  | "DELIVERED"
  | "CANCELLED";

export interface OrderResponse {
  id: string;
  restaurant_id: string;
  restaurant_name: string | null;
  status: OrderStatus;
  subtotal: number;
  delivery_fee: number;
  tax: number;
  total: number;
  delivery_address: string | null;
  eta_minutes: number;
  created_at: string;
  updated_at: string;
  items: OrderItem[];
}

export interface ToolCallEvent {
  id: string;
  tool: string;
  args: Record<string, unknown>;
  status: "success" | "error";
  result: unknown;
}
