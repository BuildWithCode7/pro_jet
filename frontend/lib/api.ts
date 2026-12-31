const API_BASE = process.env.NEXT_PUBLIC_API_URL || "/api/v1";

export async function fetchJson<T = any>(endpoint: string, options: RequestInit = {}): Promise<T> {
  const token = typeof window !== "undefined" ? localStorage.getItem("token") : null;
  const headers = new Headers(options.headers || {});
  if (token) {
    headers.set("Authorization", `Bearer ${token}`);
  }
  if (!headers.has("Content-Type") && !(options.body instanceof FormData)) {
    headers.set("Content-Type", "application/json");
  }

  const res = await fetch(`${API_BASE}${endpoint}`, {
    ...options,
    headers,
  });

  if (!res.ok) {
    const errorData = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(errorData.detail || `Request failed with status ${res.status}`);
  }

  return res.json();
}

export interface ProductVariant {
  name: string;
  options: string[];
}

export interface ProductReview {
  id: string;
  reviewer_name: string;
  rating: number;
  title: string;
  comment: string;
  verified_purchase: boolean;
  helpful_count: number;
  created_at: string;
}

export interface Product {
  id: string;
  slug: string;
  sku: string;
  title: string;
  brand: string;
  category: string;
  subcategory: string;
  description: string;
  highlights: string[];
  specs: Record<string, string>;
  variants: ProductVariant[];
  price: number;
  mrp: number;
  discount_percent: number;
  rating: number;
  review_count: number;
  stock_qty: number;
  image_url: string;
  gallery_urls: string[];
  seller_name: string;
  badge?: string | null;
  delivery_days: number;
  free_delivery: boolean;
  cash_on_delivery: boolean;
  return_window_days: number;
  warranty_months: number;
  is_featured: boolean;
  is_bestseller: boolean;
  reviews?: ProductReview[];
}

export interface StoreMeta {
  categories: { name: string; count: number }[];
  brands: string[];
  total_products: number;
}

export interface OrderItem {
  id: string;
  product_id?: string | null;
  product_title: string;
  product_slug: string;
  sku: string;
  image_url: string;
  unit_price: number;
  mrp: number;
  quantity: number;
  selected_variant: string;
  line_total: number;
  return_window_days: number;
  warranty_months: number;
}

export interface OrderTrackingEvent {
  status: string;
  title: string;
  location: string;
  detail: string;
  timestamp: string;
}

export interface ReturnRequestRecord {
  id: string;
  order_number: string;
  reason: string;
  resolution_type: string;
  comments?: string | null;
  status: string;
  refund_amount: number;
  created_at: string;
}

export interface SearchMatchProduct extends Product {
  availability_status: string;
  availability_reason: string;
  matched_attributes: string[];
  missing_attributes: string[];
}

function matchedOption(product: SearchMatchProduct, options: string[]) {
  return options.find(option =>
    product.matched_attributes.some(attribute => attribute.endsWith(": " + option)));
}

export function cartVariant(product: SearchMatchProduct) {
  return product.variants.map(({options}) => matchedOption(product, options) ?? options[0])
    .filter(Boolean).join(" / ") || "Standard";
}

export function trialRoomLink(product: SearchMatchProduct) {
  if (!["Shirts", "Hoodies & Sweatshirts", "Jeans & Bottoms"].includes(product.subcategory)) return null;
  const params = new URLSearchParams({keep: product.slug});
  for (const variant of product.variants) {
    const option = matchedOption(product, variant.options);
    if (option && ["Size", "Waist"].includes(variant.name)) params.set(variant.name.toLowerCase(), option);
  }
  return "/fashion-studio?" + params;
}

export interface SearchAgentResponse {
  thread_id: string;
  status: string;
  reply: string;
  availability_verdict: string;
  parsed_query: Record<string, any>;
  total_catalog_checked: number;
  exact_count: number;
  partial_count: number;
  out_of_stock_count: number;
  matches: SearchMatchProduct[];
  clarifying_question?: string | null;
  follow_up_suggestions: string[];
}

export interface OrderAgentResponse {
  thread_id: string;
  status: string;
  action_taken: string;
  reply: string;
  parsed_query: Record<string, any>;
  order?: Record<string, any> | null;
  orders: Record<string, any>[];
  clarifying_question?: string | null;
  follow_up_suggestions: string[];
}

export interface ReturnAgentResponse {
  thread_id: string;
  status: string;
  eligibility_status: string;
  reply: string;
  parsed_query: Record<string, any>;
  order?: Record<string, any> | null;
  return_record?: Record<string, any> | null;
  policy_summary: Record<string, any>;
  clarifying_question?: string | null;
  follow_up_suggestions: string[];
}

export interface Quote {
  subtotal: number;
  discount_amount: number;
  shipping_fee: number;
  tax_amount: number;
  total_amount: number;
  payment_methods: string[];
  demo: boolean;
}

export interface Order {
  checkout_url?: string | null;
  id: string;
  order_number: string;
  customer_name: string;
  customer_email: string;
  customer_phone: string;
  shipping_address: Record<string, string>;
  payment_method: string;
  payment_status: string;
  status: string;
  coupon_code?: string | null;
  subtotal: number;
  discount_amount: number;
  shipping_fee: number;
  tax_amount: number;
  total_amount: number;
  carrier: string;
  tracking_number: string;
  estimated_delivery: string;
  tracking_events: OrderTrackingEvent[];
  items: OrderItem[];
  returns: ReturnRequestRecord[];
  created_at: string;
  updated_at: string;
}

export const api = {
  // E-Commerce Storefront
  getStoreMeta: () => fetchJson<StoreMeta>("/store/meta"),

  getProducts: (params?: {
    q?: string;
    category?: string;
    brand?: string;
    min_price?: number;
    max_price?: number;
    min_rating?: number;
    featured_only?: boolean;
    deals_only?: boolean;
    sort?: string;
  }) => {
    const q = new URLSearchParams();
    if (params?.q) q.set("q", params.q);
    if (params?.category && params.category !== "All") q.set("category", params.category);
    if (params?.brand && params.brand !== "All") q.set("brand", params.brand);
    if (params?.min_price !== undefined) q.set("min_price", String(params.min_price));
    if (params?.max_price !== undefined) q.set("max_price", String(params.max_price));
    if (params?.min_rating !== undefined) q.set("min_rating", String(params.min_rating));
    if (params?.featured_only) q.set("featured_only", "true");
    if (params?.deals_only) q.set("deals_only", "true");
    if (params?.sort) q.set("sort", params.sort);
    const qs = q.toString();
    return fetchJson<Product[]>(`/store/products${qs ? `?${qs}` : ""}`);
  },

  getProduct: (slugOrId: string) => fetchJson<Product>(`/store/products/${encodeURIComponent(slugOrId)}`),

  updateProductStock: (slugOrId: string, stock_qty: number) =>
    fetchJson<Product>(`/store/products/${encodeURIComponent(slugOrId)}/stock`, {
      method: "PATCH",
      body: JSON.stringify({ stock_qty }),
    }),

  createProduct: (payload: {
    title: string;
    brand: string;
    category: string;
    subcategory: string;
    sku: string;
    description: string;
    price: number;
    mrp: number;
    stock_qty: number;
    image_url?: string;
    warranty_months?: number;
    return_window_days?: number;
  }) =>
    fetchJson<Product>("/store/products", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  addProductReview: (
    slugOrId: string,
    payload: { reviewer_name: string; rating: number; title: string; comment: string }
  ) =>
    fetchJson<ProductReview>(`/store/products/${encodeURIComponent(slugOrId)}/reviews`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  quote: (body: string) => fetchJson<Quote>("/store/quote", { method: "POST", body }),
  createOrder: (payload: {
    expected_total?: number;
    customer_name: string;
    customer_email: string;
    customer_phone: string;
    shipping_address: {
      full_name: string;
      phone: string;
      line1: string;
      line2?: string;
      city: string;
      state: string;
      postal_code: string;
      country: string;
    };
    payment_method: string;
    coupon_code?: string;
    items: { product_id: string; quantity: number; selected_variant: string }[];
  }) => fetchJson<Order>("/store/orders", { method: "POST", body: JSON.stringify(payload) }),

  getOrders: (params?: { email?: string; order_number?: string; status?: string }) => {
    const q = new URLSearchParams();
    if (params?.email) q.set("email", params.email);
    if (params?.order_number) q.set("order_number", params.order_number);
    if (params?.status && params.status !== "all") q.set("status", params.status);
    const qs = q.toString();
    return fetchJson<Order[]>(`/store/orders${qs ? `?${qs}` : ""}`);
  },

  getOrder: (orderRef: string) => fetchJson<Order>(`/store/orders/${encodeURIComponent(orderRef)}`),

  cancelOrder: (orderRef: string, reason: string) =>
    fetchJson<Order>(`/store/orders/${encodeURIComponent(orderRef)}/cancel`, {
      method: "POST",
      body: JSON.stringify({ reason }),
    }),

  requestReturn: (
    orderRef: string,
    payload: { reason: string; resolution_type: string; comments?: string }
  ) =>
    fetchJson<ReturnRequestRecord>(`/store/orders/${encodeURIComponent(orderRef)}/return`, {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // AI Agents
  searchAgent: (payload: {
    query: string;
    thread_id?: string | null;
    clarifications?: Record<string, any>;
  }) =>
    fetchJson<SearchAgentResponse>("/agents/search", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  orderAgent: (payload: {
    query: string;
    thread_id?: string | null;
    confirm?: boolean | null;
    clarifications?: Record<string, any>;
  }) =>
    fetchJson<OrderAgentResponse>("/agents/orders", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  returnsAgent: (payload: {
    query: string;
    thread_id?: string | null;
    confirm?: boolean | null;
    clarifications?: Record<string, any>;
  }) =>
    fetchJson<ReturnAgentResponse>("/agents/returns", {
      method: "POST",
      body: JSON.stringify(payload),
    }),

  // Customer Support Bot & Inbox
  supportChat: (payload: {
    message: string;
    ticket_id?: string | null;
    subject?: string;
    customer_email?: string;
    customer_name?: string;
  }) => fetchJson("/support/chat", { method: "POST", body: JSON.stringify(payload) }),

  getTickets: (params?: { status?: string; priority?: string; category?: string }) => {
    const q = new URLSearchParams();
    if (params?.status) q.set("status", params.status);
    if (params?.priority) q.set("priority", params.priority);
    if (params?.category) q.set("category", params.category);
    const qs = q.toString();
    return fetchJson(`/support/tickets${qs ? `?${qs}` : ""}`);
  },

  getTicket: (id: string) => fetchJson(`/support/tickets/${id}`),

  createTicket: (payload: {
    subject: string;
    message: string;
    customer_email?: string;
    customer_name?: string;
  }) => fetchJson("/support/tickets", { method: "POST", body: JSON.stringify(payload) }),

  replyToTicket: (id: string, payload: { message: string; clarifications?: Record<string, any> }) =>
    fetchJson(`/support/tickets/${id}/reply`, { method: "POST", body: JSON.stringify(payload) }),

  submitAgentDecision: (
    id: string,
    payload: { approved: boolean; reply_hash: string; edited_reply?: string; comments?: string }
  ) => fetchJson(`/support/tickets/${id}/agent-decision`, { method: "POST", body: JSON.stringify(payload) }),

  getSupportAnalytics: () => fetchJson("/support/analytics"),

  // Knowledge Base
  getKnowledgeSources: () => fetchJson("/knowledge/sources"),
  uploadKnowledgeSource: (formData: FormData) =>
    fetchJson("/knowledge/sources", { method: "POST", body: formData }),
};


export type StockPlan = {
  scenario: boolean;
  as_of: string;
  window: number;
  minimum_orders: number;
  lead: number;
  buffer: number;
  rows: {
    sku: string;
    title: string;
    stock: number;
    units: number;
    orders: number;
    cover: number | null;
    suggested: number | null;
    status: "empty" | "urgent" | "watch" | "reorder" | "covered";
  }[];
};

export function getStockPlan(lead: number, buffer: number, scenario: boolean, signal: AbortSignal) {
  const query = new URLSearchParams({lead: String(lead), buffer: String(buffer), scenario: String(scenario)});
  return fetchJson<StockPlan>("/store/inventory/replenishment?" + query, {signal, cache: "no-store"});
}

export function planCsv(plan: StockPlan) {
  const quote = (value: string | number | null) => {
    const text = String(value ?? "");
    const safe = /^[\s]*[=+@-]/.test(text) ? "'" + text : text;
    return '"' + safe.replaceAll('"', '""') + '"';
  };
  const rows = plan.rows.filter(r => r.suggested || r.status === "empty").map(r =>
    [plan.scenario ? "Simulation" : "Store", plan.as_of, plan.lead, plan.buffer, r.sku, r.title,
     r.stock, r.units, r.orders, r.cover, r.status, r.suggested ?? "Manual review"].map(quote).join(","));
  return ["Source,As of,Lead days,Buffer days,SKU,Item,Stock,Units ordered,Orders,Cover days,Status,Order quantity", ...rows].join("\r\n");
}
