document.addEventListener("DOMContentLoaded", () => {
    const CART_STORAGE_KEY = "pappu_singhara_cart";
    const SHOP_WHATSAPP_NUMBER = "919334010060";

    const navbar = document.getElementById("navbar");
    const hamburgerBtn = document.getElementById("hamburgerBtn");
    const navLinks = document.getElementById("navLinks");
    const cartCountEl = document.getElementById("cartCount");

    // Cart drawer elements
    const openCartBtn = document.getElementById("openCartBtn");
    const closeCartBtn = document.getElementById("closeCartBtn");
    const cartDrawer = document.getElementById("cartDrawer");
    const cartBackdrop = document.getElementById("cartBackdrop");
    const cartItemsContainer = document.getElementById("cartItemsContainer");
    const cartSubtotalEl = document.getElementById("cartSubtotal");
    const cartDrawerFooter = document.getElementById("cartDrawerFooter");

    // Checkout elements
    const checkoutForm = document.getElementById("checkoutForm");
    const checkoutContent = document.getElementById("checkoutContent");
    const checkoutEmptyState = document.getElementById("checkoutEmptyState");
    const checkoutSummaryItems = document.getElementById("checkoutSummaryItems");
    const checkoutSubtotalEl = document.getElementById("checkoutSubtotal");
    const checkoutTotalEl = document.getElementById("checkoutTotal");
    const checkoutAlert = document.getElementById("checkoutAlert");
    const placeOrderBtn = document.getElementById("placeOrderBtn");
    const whatsappOrderBtn = document.getElementById("whatsappOrderBtn");

    // Sticky navbar shadow on scroll
    window.addEventListener("scroll", () => {
        if (navbar) {
            navbar.classList.toggle("scrolled", window.scrollY > 12);
        }
    });

    // Mobile navigation toggle
    if (hamburgerBtn && navLinks) {
        hamburgerBtn.addEventListener("click", () => {
            const isOpen = navLinks.classList.toggle("open");
            hamburgerBtn.setAttribute("aria-expanded", String(isOpen));
        });

        navLinks.querySelectorAll("a").forEach((link) => {
            link.addEventListener("click", () => {
                navLinks.classList.remove("open");
                hamburgerBtn.setAttribute("aria-expanded", "false");
            });
        });
    }

    // Cart helpers
    function loadCart() {
        try {
            const raw = localStorage.getItem(CART_STORAGE_KEY);
            const parsed = raw ? JSON.parse(raw) : [];
            return Array.isArray(parsed) ? parsed : [];
        } catch {
            return [];
        }
    }

    function saveCart(cart) {
        localStorage.setItem(CART_STORAGE_KEY, JSON.stringify(cart));
    }

    function getCartTotals(cart) {
        return cart.reduce(
            (acc, item) => {
                acc.count += item.quantity;
                acc.subtotal += item.price * item.quantity;
                return acc;
            },
            { count: 0, subtotal: 0 }
        );
    }

    function formatINR(amount) {
        return `₹${Math.round(amount)}`;
    }

    function openCart() {
        if (!cartDrawer || !cartBackdrop) return;
        cartDrawer.classList.add("open");
        cartBackdrop.classList.add("open");
        cartDrawer.setAttribute("aria-hidden", "false");
    }

    function closeCart() {
        if (!cartDrawer || !cartBackdrop) return;
        cartDrawer.classList.remove("open");
        cartBackdrop.classList.remove("open");
        cartDrawer.setAttribute("aria-hidden", "true");
    }

    function renderCart() {
        const cart = loadCart();
        const { count, subtotal } = getCartTotals(cart);

        if (cartCountEl) {
            cartCountEl.textContent = String(count);
        }

        if (cartItemsContainer) {
            if (cart.length === 0) {
                cartItemsContainer.innerHTML = `
                    <div class="cart-empty">
                        <p>Your cart is empty.</p>
                        <small>Add hot Singhara, Kachori, or Sweets to get started.</small>
                    </div>
                `;
                if (cartDrawerFooter) cartDrawerFooter.style.display = "none";
            } else {
                if (cartDrawerFooter) cartDrawerFooter.style.display = "block";
                cartItemsContainer.innerHTML = cart
                    .map(
                        (item) => `
                        <div class="cart-item" data-id="${item.id}">
                            <div class="cart-item-info">
                                <strong>${item.name}</strong>
                                <span class="cart-item-hi">${item.name_hi || ""}</span>
                                <span class="cart-item-price">${formatINR(item.price)} each</span>
                            </div>
                            <div class="cart-item-controls">
                                <div class="qty-box">
                                    <button type="button" class="qty-btn" data-action="decrease" data-id="${item.id}" aria-label="Decrease quantity">-</button>
                                    <span>${item.quantity}</span>
                                    <button type="button" class="qty-btn" data-action="increase" data-id="${item.id}" aria-label="Increase quantity">+</button>
                                </div>
                                <button type="button" class="remove-item-btn" data-action="remove" data-id="${item.id}" aria-label="Remove item">Remove</button>
                            </div>
                        </div>
                    `
                    )
                    .join("");
            }
        }

        if (cartSubtotalEl) {
            cartSubtotalEl.textContent = formatINR(subtotal);
        }

        renderCheckoutSummary(cart, subtotal);
    }

    function renderCheckoutSummary(cart, subtotal) {
        if (!checkoutContent || !checkoutEmptyState || !checkoutSummaryItems) return;

        if (cart.length === 0) {
            checkoutContent.style.display = "none";
            checkoutEmptyState.style.display = "block";
            return;
        }

        checkoutContent.style.display = "grid";
        checkoutEmptyState.style.display = "none";

        checkoutSummaryItems.innerHTML = cart
            .map(
                (item) => `
                <div class="summary-item-row">
                    <div>
                        <strong>${item.name}</strong>
                        <span class="hindi-inline">(${item.name_hi || ""})</span>
                        <small>× ${item.quantity} @ ${formatINR(item.price)}</small>
                    </div>
                    <strong>${formatINR(item.price * item.quantity)}</strong>
                </div>
            `
            )
            .join("");

        if (checkoutSubtotalEl) checkoutSubtotalEl.textContent = formatINR(subtotal);
        if (checkoutTotalEl) checkoutTotalEl.textContent = formatINR(subtotal);
    }

    function addToCart(product) {
        const cart = loadCart();
        const existing = cart.find((item) => item.id === product.id);
        if (existing) {
            existing.quantity += 1;
        } else {
            cart.push({ ...product, quantity: 1 });
        }
        saveCart(cart);
        renderCart();
    }

    function updateItemQuantity(id, action) {
        let cart = loadCart();
        if (action === "increase") {
            cart = cart.map((item) =>
                item.id === id ? { ...item, quantity: item.quantity + 1 } : item
            );
        } else if (action === "decrease") {
            cart = cart
                .map((item) =>
                    item.id === id ? { ...item, quantity: item.quantity - 1 } : item
                )
                .filter((item) => item.quantity > 0);
        } else if (action === "remove") {
            cart = cart.filter((item) => item.id !== id);
        }
        saveCart(cart);
        renderCart();
    }

    // Bind "+ Add" buttons
    document.querySelectorAll(".add-to-cart-btn").forEach((btn) => {
        btn.addEventListener("click", () => {
            const product = {
                id: Number(btn.dataset.id),
                name: btn.dataset.name,
                name_hi: btn.dataset.nameHi || "",
                price: Number(btn.dataset.price),
            };
            addToCart(product);

            const originalText = btn.textContent;
            btn.textContent = "Added ✓";
            btn.disabled = true;
            setTimeout(() => {
                btn.textContent = originalText;
                btn.disabled = false;
            }, 700);
        });
    });

    // Cart drawer events
    if (openCartBtn) openCartBtn.addEventListener("click", openCart);
    if (closeCartBtn) closeCartBtn.addEventListener("click", closeCart);
    if (cartBackdrop) cartBackdrop.addEventListener("click", closeCart);

    if (cartItemsContainer) {
        cartItemsContainer.addEventListener("click", (e) => {
            const target = e.target.closest("button[data-action]");
            if (!target) return;
            const id = Number(target.dataset.id);
            const action = target.dataset.action;
            updateItemQuantity(id, action);
        });
    }

    // Checkout validation & helpers
    function showCheckoutAlert(message) {
        if (!checkoutAlert) return;
        checkoutAlert.textContent = message;
        checkoutAlert.style.display = "block";
    }

    function hideCheckoutAlert() {
        if (!checkoutAlert) return;
        checkoutAlert.style.display = "none";
    }

    function getCheckoutFormValues() {
        return {
            customer_name: (document.getElementById("customerName")?.value || "").trim(),
            phone: (document.getElementById("customerPhone")?.value || "").trim(),
            delivery_address: (document.getElementById("deliveryAddress")?.value || "").trim(),
            payment_method: document.getElementById("paymentMethod")?.value || "Cash on Delivery",
            notes: (document.getElementById("orderNotes")?.value || "").trim(),
        };
    }

    function validateCheckoutValues(values, cart) {
        if (cart.length === 0) {
            return "Your cart is empty.";
        }
        if (values.customer_name.length < 2) {
            return "Please enter your full name.";
        }
        const digits = values.phone.replace(/\D/g, "");
        if (digits.length < 10 || digits.length > 13) {
            return "Please enter a valid 10-digit mobile number.";
        }
        if (values.delivery_address.length < 5) {
            return "Please enter your complete delivery address.";
        }
        return null;
    }

    // Submit order to Flask backend
    if (checkoutForm) {
        checkoutForm.addEventListener("submit", async (e) => {
            e.preventDefault();
            hideCheckoutAlert();

            const cart = loadCart();
            const values = getCheckoutFormValues();
            const errorMsg = validateCheckoutValues(values, cart);
            if (errorMsg) {
                showCheckoutAlert(errorMsg);
                return;
            }

            if (placeOrderBtn) {
                placeOrderBtn.disabled = true;
                placeOrderBtn.textContent = "Placing Order...";
            }

            try {
                const csrfToken = document.querySelector('meta[name="csrf-token"]')?.getAttribute("content") || "";
                const response = await fetch("/api/orders", {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "X-CSRF-Token": csrfToken,
                    },
                    body: JSON.stringify({
                        ...values,
                        items: cart.map((i) => ({ id: i.id, quantity: i.quantity })),
                    }),
                });
                const data = await response.json();

                if (!response.ok) {
                    showCheckoutAlert(data.error || "Could not place order. Please try again.");
                    if (placeOrderBtn) {
                        placeOrderBtn.disabled = false;
                        placeOrderBtn.textContent = "Place Order Now";
                    }
                    return;
                }

                localStorage.removeItem(CART_STORAGE_KEY);
                window.location.href = data.redirect_url;
            } catch {
                showCheckoutAlert("Network error. Please check your connection and try again.");
                if (placeOrderBtn) {
                    placeOrderBtn.disabled = false;
                    placeOrderBtn.textContent = "Place Order Now";
                }
            }
        });
    }

    // WhatsApp ordering button
    if (whatsappOrderBtn) {
        whatsappOrderBtn.addEventListener("click", () => {
            hideCheckoutAlert();
            const cart = loadCart();
            const values = getCheckoutFormValues();
            const errorMsg = validateCheckoutValues(values, cart);
            if (errorMsg) {
                showCheckoutAlert(errorMsg);
                return;
            }

            const { subtotal } = getCartTotals(cart);
            const itemLines = cart
                .map(
                    (item, idx) =>
                        `${idx + 1}. ${item.name} (${item.name_hi}) x ${item.quantity} @ ${formatINR(item.price)} = ${formatINR(item.price * item.quantity)}`
                )
                .join("\n");

            const message = [
                "*New Order — Pappu Singhara Shop (Jharia)*",
                "",
                `*Customer:* ${values.customer_name}`,
                `*Mobile:* ${values.phone}`,
                `*Address:* ${values.delivery_address}`,
                `*Payment:* ${values.payment_method}`,
                values.notes ? `*Instructions:* ${values.notes}` : null,
                "",
                "*Ordered Items:*",
                itemLines,
                "",
                `*Total Amount:* ${formatINR(subtotal)}`,
            ]
                .filter(Boolean)
                .join("\n");

            const whatsappUrl = `https://wa.me/${SHOP_WHATSAPP_NUMBER}?text=${encodeURIComponent(message)}`;
            window.open(whatsappUrl, "_blank", "noopener,noreferrer");
        });
    }

    // Initial render
    renderCart();
});
