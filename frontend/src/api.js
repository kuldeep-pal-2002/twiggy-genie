const API_BASE = import.meta.env.VITE_API_BASE_URL || "http://127.0.0.1:8000";

export async function apiRequest(path, options = {}) {
  const token = localStorage.getItem("twiggy_token");

  const headers = {
    "Content-Type": "application/json",
    ...options.headers,
  };

  if (token) {
    headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(`${API_BASE}${path}`, {
    ...options,
    headers,
  });

  const data = await response.json().catch(() => ({}));

  if (!response.ok) {
    const message =
      typeof data.detail === "string"
        ? data.detail
        : data.detail?.message || data.message || "Something went wrong";

    throw new Error(message);
  }

  return data;
}

export const api = {
  register: (profile) =>
    apiRequest("/api/eval/token", {
      method: "POST",
      body: JSON.stringify(profile),
    }),

  me: () => apiRequest("/api/me"),

  restaurants: (filters = {}) => {
    const params = new URLSearchParams(filters);
    return apiRequest(`/api/restaurants?${params}`);
  },

  menu: (restaurantId) =>
    apiRequest(`/api/restaurants/${restaurantId}/menu`),

  addToCart: (dishId, quantity = 1) =>
    apiRequest("/api/cart/items", {
      method: "POST",
      body: JSON.stringify({ dish_id: dishId, quantity }),
    }),

  cart: () => apiRequest("/api/cart"),

  updateCart: (dishId, quantity) =>
    apiRequest(`/api/cart/items/${dishId}`, {
      method: "PUT",
      body: JSON.stringify({ quantity }),
    }),

  removeFromCart: (dishId) =>
    apiRequest(`/api/cart/items/${dishId}`, {
      method: "DELETE",
    }),

  previewOrder: () =>
    apiRequest("/api/orders/preview", { method: "POST" }),

  approveOrder: (confirmationId) =>
    apiRequest("/api/orders/approve", {
      method: "POST",
      body: JSON.stringify({ confirmation_id: confirmationId }),
    }),

  placeOrder: (confirmationId) =>
    apiRequest("/api/orders/place", {
      method: "POST",
      body: JSON.stringify({ confirmation_id: confirmationId }),
    }),

  orders: () => apiRequest("/api/orders"),

  trackOrder: (orderId) =>
    apiRequest(`/api/orders/${orderId}`),

  cancelOrder: (orderId) =>
    apiRequest(`/api/orders/${orderId}/cancel`, {
      method: "POST",
    }),

  chat: (message, history = []) =>
    apiRequest("/api/chat", {
      method: "POST",
      body: JSON.stringify({ message, history }),
    }),
};
