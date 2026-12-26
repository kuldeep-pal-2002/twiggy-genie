
import { useEffect, useState } from "react";
import { api } from "./api";
import "./App.css";

const emptyProfile = {
  diet: "veg",
  allergens: "",
  city: "Bengaluru",
  budget: 500,
};

function getList(data, keys = []) {
  if (Array.isArray(data)) return data;

  for (const key of keys) {
    if (Array.isArray(data?.[key])) return data[key];
  }

  return [];
}

function money(value) {
  return `₹${Number(value || 0).toFixed(2)}`;
}

function App() {
  const [token, setToken] = useState(
    localStorage.getItem("twiggy_token")
  );

  const [profile, setProfile] = useState(emptyProfile);
  const [user, setUser] = useState(null);

  const [restaurants, setRestaurants] = useState([]);
  const [selectedRestaurant, setSelectedRestaurant] = useState(null);
  const [menu, setMenu] = useState([]);

  const [cart, setCart] = useState(null);
  const [preview, setPreview] = useState(null);
  const [orders, setOrders] = useState([]);

  const [search, setSearch] = useState("");
  const [activeTab, setActiveTab] = useState("restaurants");

  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const [chatMessage, setChatMessage] = useState("");
  const [chatHistory, setChatHistory] = useState([]);

  // Common API operation handler
  async function run(action) {
    setError("");
    setNotice("");
    setLoading(true);

    try {
      return await action();
    } catch (err) {
      setError(err.message || "Something went wrong.");
      return null;
    } finally {
      setLoading(false);
    }
  }

  // Load logged-in user
  async function loadUser() {
    const result = await api.me();

    setUser(result.user || result);

    setProfile((old) => ({
      ...old,
      diet: result.user?.diet || result.diet || old.diet,
      city: result.user?.city || result.city || old.city,
      budget: result.user?.budget || result.budget || old.budget,
    }));
  }

  // Load restaurants
  async function loadRestaurants() {
    const result = await api.restaurants();

    setRestaurants(
      getList(result, ["restaurants", "items", "data"])
    );
  }

  // Load cart
  async function loadCart() {
    const result = await api.cart();
    setCart(result);
  }

  // Load order history
  async function loadOrders() {
    const result = await api.orders();

    setOrders(
      getList(result, ["orders", "items", "data"])
    );
  }

  // Initialize application after login
  useEffect(() => {
    if (!token) return;

    run(async () => {
      await loadUser();

      await Promise.all([
        loadRestaurants(),
        loadCart(),
      ]);
    });
  }, [token]);

  // Register a new user
  async function register(event) {
    event.preventDefault();

    const result = await run(() =>
      api.register({
        diet: profile.diet,
        allergens: profile.allergens
          .split(",")
          .map((item) => item.trim())
          .filter(Boolean),
        city: profile.city,
        budget: Number(profile.budget),
      })
    );

    if (result?.token) {
      localStorage.setItem("twiggy_token", result.token);
      setToken(result.token);
      setNotice("Your profile is ready!");
    }
  }

  // Logout
  function logout() {
    localStorage.removeItem("twiggy_token");

    setToken(null);
    setUser(null);

    setRestaurants([]);
    setSelectedRestaurant(null);
    setMenu([]);

    setCart(null);
    setPreview(null);
    setOrders([]);

    setChatHistory([]);
  }

  // Open restaurant menu
  async function openRestaurant(restaurant) {
    setSelectedRestaurant(restaurant);
    setMenu([]);

    setActiveTab("restaurants");

    await run(async () => {
      const result = await api.menu(restaurant.id);

      setMenu(
        getList(result, ["dishes", "menu", "items", "data"])
      );
    });
  }

  // Add dish to cart
  async function addDish(dish) {
    await run(async () => {
      await api.addToCart(dish.id, 1);

      await loadCart();

      setNotice(`${dish.name} added to your cart.`);
    });
  }

  // Update cart quantity
  async function changeQuantity(item, quantity) {
    if (quantity < 1) {
      await removeDish(item);
      return;
    }

    await run(async () => {
      await api.updateCart(
        item.dish_id || item.dish?.id,
        quantity
      );

      await loadCart();
    });
  }

  // Remove item from cart
  async function removeDish(item) {
    await run(async () => {
      await api.removeFromCart(
        item.dish_id || item.dish?.id
      );

      await loadCart();

      setNotice("Item removed from cart.");
    });
  }

  // Generate order preview
  async function createPreview() {
    const result = await run(() => api.previewOrder());

    if (result) {
      setPreview(result);
      setActiveTab("cart");
    }
  }

  // Explicitly approve and place order
  async function confirmOrder() {
    if (!preview) return;

    const confirmationId =
      preview.confirmation_id ||
      preview.confirmation?.id;

    if (!confirmationId) {
      setError(
        "Confirmation ID missing. Please preview your order again."
      );
      return;
    }

    const result = await run(async () => {
      // First approve the confirmation
      await api.approveOrder(confirmationId);

      // Then place the order
      return await api.placeOrder(confirmationId);
    });

    if (result) {
      setPreview(null);

      await Promise.all([
        loadCart(),
        loadOrders(),
      ]);

      setNotice("Your order has been placed successfully!");

      setActiveTab("orders");
    }
  }

  // Load orders
  async function showOrders() {
    setActiveTab("orders");

    await run(loadOrders);
  }

  // Track order
  async function trackOrder(orderId) {
    const result = await run(() =>
      api.trackOrder(orderId)
    );

    if (result) {
      setNotice(
        JSON.stringify(result, null, 2)
      );
    }
  }

  // Cancel order
  async function cancelOrder(orderId) {
    const confirmed = window.confirm(
      "Are you sure you want to cancel this order?"
    );

    if (!confirmed) return;

    const result = await run(() =>
      api.cancelOrder(orderId)
    );

    if (result) {
      await loadOrders();

      setNotice("Order cancellation completed.");
    }
  }

  // AI assistant chat
  async function sendChat(event) {
    event.preventDefault();

    if (!chatMessage.trim()) return;

    const message = chatMessage.trim();

    setChatMessage("");

    const nextHistory = [
      ...chatHistory,
      {
        role: "user",
        content: message,
      },
    ];

    setChatHistory(nextHistory);

    const result = await run(() =>
      api.chat(message, chatHistory)
    );

    if (result) {
      const reply =
        result.response ||
        "I couldn't generate a response.";

      setChatHistory([
        ...nextHistory,
        {
          role: "assistant",
          content: reply,
        },
      ]);
    }
  }

  // Restaurant search
  const filteredRestaurants = restaurants.filter(
    (restaurant) =>
      (restaurant.name || "")
        .toLowerCase()
        .includes(search.toLowerCase())
  );

  // Cart information
  const cartItems = getList(
    cart,
    ["items", "cart_items", "data"]
  );

  const cartTotal =
    cart?.total ??
    cart?.total_amount ??
    cartItems.reduce(
      (sum, item) =>
        sum +
        Number(
          item.subtotal ||
          item.total ||
          item.unit_price ||
          item.price ||
          0
        ) *
        (
          item.subtotal || item.total
            ? 1
            : Number(item.quantity || 1)
        ),
      0
    );

  // Registration screen
  if (!token) {
    return (
      <main className="auth-page">
        <section className="auth-card">

          <div className="brand-mark">T</div>

          <p className="eyebrow">
            YOUR FOOD, YOUR WAY
          </p>

          <h1>
            Welcome to Twiggy Genie<span>.</span>
          </h1>

          <p className="muted">
            Discover food, find your favourites,
            and order with your personal AI assistant.
          </p>

          <form
            onSubmit={register}
            className="profile-form"
          >

            <label>
              Food preference

              <select
                value={profile.diet}
                onChange={(e) =>
                  setProfile({
                    ...profile,
                    diet: e.target.value,
                  })
                }
              >
                <option value="veg">
                  Vegetarian
                </option>

                <option value="jain">
                  Jain
                </option>

                <option value="eggetarian">
                  Eggetarian
                </option>

                <option value="nonveg">
                  Non-vegetarian
                </option>
              </select>
            </label>

            <label>
              Allergens
              <span className="muted">
                (comma separated)
              </span>

              <input
                value={profile.allergens}
                onChange={(e) =>
                  setProfile({
                    ...profile,
                    allergens: e.target.value,
                  })
                }
                placeholder="e.g. peanuts, dairy"
              />
            </label>

            <label>
              City

              <input
                required
                value={profile.city}
                onChange={(e) =>
                  setProfile({
                    ...profile,
                    city: e.target.value,
                  })
                }
                placeholder="Your city"
              />
            </label>

            <label>
              Budget per order (₹)

              <input
                required
                min="1"
                type="number"
                value={profile.budget}
                onChange={(e) =>
                  setProfile({
                    ...profile,
                    budget: e.target.value,
                  })
                }
              />
            </label>

            {error && (
              <p className="error">{error}</p>
            )}

            <button
              className="primary-btn"
              disabled={loading}
            >
              {loading ? "Setting up..." : "Get started"}
            </button>

          </form>

          <p className="tiny-note">
            Your food journey starts here.
          </p>

        </section>
      </main>
    );
  }

  // Main application
  return (
    <div className="app-shell">

      {/* Navigation */}
      <header className="topbar">

        <div className="brand">
          <div className="brand-mark small">T</div>
          <span>Twiggy Genie</span>
        </div>

        <nav className="nav-links">

          <button
            className={
              activeTab === "restaurants" ? "active" : ""
            }
            onClick={() => setActiveTab("restaurants")}
          >
            Discover
          </button>

          <button
            className={
              activeTab === "cart" ? "active" : ""
            }
            onClick={() => setActiveTab("cart")}
          >
            Cart
          </button>

          <button
            className={
              activeTab === "orders" ? "active" : ""
            }
            onClick={showOrders}
          >
            My orders
          </button>

          <button
            className={
              activeTab === "assistant" ? "active" : ""
            }
            onClick={() => setActiveTab("assistant")}
          >
            AI assistant
          </button>

        </nav>

        <button
          className="logout-btn"
          onClick={logout}
        >
          Sign out
        </button>

      </header>

      <main className="main-content">

        {/* Welcome section */}
        <section className="welcome-row">

          <div>
            <p className="eyebrow">
              GOOD FOOD. GOOD MOOD.
            </p>

            <h1>
              What are you craving today?
            </h1>

            <p className="muted">
              {user?.city || profile.city}
              {" · "}
              Budget{" "}
              {money(user?.budget || profile.budget)}
            </p>
          </div>

          <div className="welcome-illustration">
            🍜
          </div>

        </section>

        {/* Notifications */}
        {error && (
          <div className="alert error-alert">
            {error}
          </div>
        )}

        {notice && (
          <div className="alert success-alert">
            {notice}
          </div>
        )}

        {loading && (
          <p className="loading-text">
            Please wait...
          </p>
        )}

        {/* Restaurants */}
        {activeTab === "restaurants" && (
          <>

            <section className="section-heading">

              <div>
                <p className="eyebrow">EXPLORE</p>
                <h2>Restaurants near you</h2>
              </div>

              <input
                className="search-input"
                placeholder="Search restaurants..."
                value={search}
                onChange={(e) =>
                  setSearch(e.target.value)
                }
              />

            </section>

            {/* Selected restaurant menu */}
            {selectedRestaurant && (
              <section className="menu-section">

                <div className="menu-heading">

                  <div>
                    <p className="eyebrow">
                      RESTAURANT MENU
                    </p>

                    <h2>
                      {selectedRestaurant.name}
                    </h2>

                    <p className="muted">
                      {selectedRestaurant.cuisine ||
                        selectedRestaurant.description ||
                        ""}
                    </p>
                  </div>

                  <button
                    className="secondary-btn"
                    onClick={() => {
                      setSelectedRestaurant(null);
                      setMenu([]);
                    }}
                  >
                    ← All restaurants
                  </button>

                </div>

                <div className="dish-grid">

                  {menu.map((dish) => (
                    <article
                      className="dish-card"
                      key={dish.id}
                    >

                      <div className="dish-emoji">
                        🍽️
                      </div>

                      <div className="dish-info">

                        <h3>{dish.name}</h3>

                        <p className="muted">
                          {dish.description ||
                            dish.veg_type ||
                            "Freshly prepared"}
                        </p>

                        <div className="dish-bottom">

                          <strong>
                            {money(
                              dish.price ?? dish.unit_price
                            )}
                          </strong>

                          <button
                            className="add-btn"
                            onClick={() => addDish(dish)}
                          >
                            + Add
                          </button>

                        </div>

                      </div>

                    </article>
                  ))}

                </div>

                {menu.length === 0 && !loading && (
                  <p className="empty-state">
                    No dishes found for this restaurant.
                  </p>
                )}

              </section>
            )}

            {/* Restaurant list */}
            {!selectedRestaurant && (
              <div className="restaurant-grid">

                {filteredRestaurants.map((restaurant) => (
                  <article
                    className="restaurant-card"
                    key={restaurant.id}
                  >

                    <div className="restaurant-art">
                      🥘
                    </div>

                    <div className="restaurant-info">

                      <div className="restaurant-title">

                        <h3>{restaurant.name}</h3>

                        {restaurant.rating && (
                          <span className="rating">
                            ★ {restaurant.rating}
                          </span>
                        )}

                      </div>

                      <p className="muted">
                        {restaurant.cuisine ||
                          restaurant.description ||
                          "Restaurant"}
                      </p>

                      <button
                        className="secondary-btn full-btn"
                        onClick={() =>
                          openRestaurant(restaurant)
                        }
                      >
                        View menu →
                      </button>

                    </div>

                  </article>
                ))}

              </div>
            )}

            {filteredRestaurants.length === 0 &&
              !loading && (
                <p className="empty-state">
                  No restaurants found. Try another search.
                </p>
              )}

          </>
        )}

        {/* Cart */}
        {activeTab === "cart" && (
          <section className="content-panel">

            <p className="eyebrow">
              YOUR SELECTION
            </p>

            <h2>Your cart</h2>

            {cartItems.length === 0 ? (

              <p className="empty-state">
                Your cart is empty.
                Explore restaurants to add dishes.
              </p>

            ) : (

              <>

                <div className="cart-list">

                  {cartItems.map((item, index) => {

                    const dish = item.dish || item;

                    const dishId =
                      item.dish_id || dish.id;

                    const quantity =
                      Number(item.quantity || 1);

                    const price =
                      Number(
                        item.unit_price ||
                        dish.price ||
                        0
                      );

                    return (
                      <div
                        className="cart-item"
                        key={dishId || index}
                      >

                        <div className="cart-dish-icon">
                          🍴
                        </div>

                        <div className="cart-dish-name">

                          <h3>
                            {item.dish_name ||
                              dish.name ||
                              "Dish"}
                          </h3>

                          <p className="muted">
                            {money(price)} each
                          </p>

                        </div>

                        <div className="quantity-control">

                          <button
                            onClick={() =>
                              changeQuantity(
                                item,
                                quantity - 1
                              )
                            }
                          >
                            −
                          </button>

                          <span>{quantity}</span>

                          <button
                            onClick={() =>
                              changeQuantity(
                                item,
                                quantity + 1
                              )
                            }
                          >
                            +
                          </button>

                        </div>

                        <strong>
                          {money(
                            item.subtotal ||
                            price * quantity
                          )}
                        </strong>

                        <button
                          className="remove-btn"
                          onClick={() => removeDish(item)}
                        >
                          Remove
                        </button>

                      </div>
                    );
                  })}

                </div>

                <div className="cart-total">

                  <span>Cart total</span>

                  <strong>
                    {money(cartTotal)}
                  </strong>

                </div>

                {!preview ? (

                  <button
                    className="primary-btn order-btn"
                    onClick={createPreview}
                    disabled={loading}
                  >
                    Review order
                  </button>

                ) : (

                  <div className="preview-panel">

                    <p className="eyebrow">
                      FINAL REVIEW
                    </p>

                    <h3>Order preview</h3>

                    <p className="muted">
                      Please review your order before
                      confirming. This action will place
                      your order.
                    </p>

                    <pre>
                      {JSON.stringify(
                        preview,
                        null,
                        2
                      )}
                    </pre>

                    <div className="preview-actions">

                      <button
                        className="secondary-btn"
                        onClick={() => setPreview(null)}
                      >
                        Go back
                      </button>

                      <button
                        className="primary-btn"
                        onClick={confirmOrder}
                        disabled={loading}
                      >
                        Confirm & place order
                      </button>

                    </div>

                  </div>

                )}

              </>

            )}

          </section>
        )}

        {/* Order history */}
        {activeTab === "orders" && (
          <section className="content-panel">

            <p className="eyebrow">
              ORDER HISTORY
            </p>

            <h2>Your orders</h2>

            {orders.length === 0 ? (

              <p className="empty-state">
                You haven't placed any orders yet.
              </p>

            ) : (

              <div className="orders-list">

                {orders.map((order, index) => {

                  // Backend returns order_id, not id
                  const orderId =
                    order.order_id || order.id;

                  return (
                    <article
                      className="order-card"
                      key={orderId || index}
                    >

                      <div>

                        <h3>
                          Order #{orderId}
                        </h3>

                        <p className="muted">
                          {order.status ||
                            order.order_status ||
                            "Order placed"}
                        </p>

                        <strong>
                          {money(
                            order.total_amount ||
                            order.total
                          )}
                        </strong>

                      </div>

                      <div className="order-actions">

                        <button
                          className="secondary-btn"
                          onClick={() =>
                            trackOrder(orderId)
                          }
                        >
                          Track
                        </button>

                        <button
                          className="remove-btn"
                          onClick={() =>
                            cancelOrder(orderId)
                          }
                        >
                          Cancel
                        </button>

                      </div>

                    </article>
                  );
                })}

              </div>

            )}

          </section>
        )}

        {/* AI Assistant */}
        {activeTab === "assistant" && (
          <section className="content-panel assistant-panel">

            <p className="eyebrow">
              YOUR PERSONAL FOOD GUIDE
            </p>

            <h2>Ask Twiggy Genie</h2>

            <p className="muted">
              Ask for food suggestions, restaurants,
              or help with your order.
            </p>

            <div className="chat-messages">

              {chatHistory.length === 0 && (
                <div className="assistant-bubble">
                  Hi! 👋 What would you like to eat today?
                </div>
              )}

              {chatHistory.map((message, index) => (

                <div
                  key={index}
                  className={`chat-bubble ${
                    message.role === "user"
                      ? "user-bubble"
                      : "assistant-bubble"
                  }`}
                >
                  {message.content}
                </div>

              ))}

            </div>

            <form
              className="chat-form"
              onSubmit={sendChat}
            >

              <input
                value={chatMessage}
                onChange={(e) =>
                  setChatMessage(e.target.value)
                }
                placeholder="Ask Twiggy Genie..."
              />

              <button
                className="primary-btn"
                disabled={loading}
              >
                Send
              </button>

            </form>

          </section>
        )}

      </main>

      <footer className="footer">

        <span>© 2026 Twiggy Genie</span>

        <span>Made for food lovers.</span>

      </footer>

    </div>
  );
}

export default App;
