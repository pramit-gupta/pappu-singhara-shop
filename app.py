from datetime import datetime
import os
import re
import secrets
import sqlite3
from flask import Flask, abort, jsonify, render_template, request, session, url_for
from werkzeug.middleware.proxy_fix import ProxyFix
from admin_routes import admin_bp
from config import Config
from database import close_db, get_db, init_db, seed_initial_data


def create_app():
    """Application factory for Pappu Singhara Shop."""
    app = Flask(__name__)
    app.config.from_object(Config)
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

    # Register blueprints & database teardown
    app.register_blueprint(admin_bp)
    app.teardown_appcontext(close_db)

    def get_csrf_token():
        if "_csrf_token" not in session:
            session["_csrf_token"] = secrets.token_hex(32)
        return session["_csrf_token"]

    @app.context_processor
    def inject_csrf_token():
        return {"csrf_token": get_csrf_token}

    @app.before_request
    def csrf_protect():
        if request.method in ("POST", "PUT", "DELETE"):
            expected = session.get("_csrf_token")
            if request.is_json:
                provided = request.headers.get("X-CSRF-Token")
            else:
                provided = request.form.get("csrf_token")
            if not expected or not provided or not secrets.compare_digest(expected, provided):
                if request.is_json or request.path.startswith("/api/"):
                    return jsonify({"error": "Invalid or missing CSRF token. Please refresh the page."}), 403
                abort(403)

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "SAMEORIGIN"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        return response

    @app.errorhandler(404)
    def not_found_error(error):
        return render_template("404.html"), 404

    @app.errorhandler(500)
    @app.errorhandler(sqlite3.Error)
    def internal_error(error):
        return render_template("500.html"), 500

    # Ensure persistent directories exist and initialize database
    os.makedirs(os.path.dirname(Config.DATABASE_PATH), exist_ok=True)
    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    with app.app_context():
        init_db()
        seed_initial_data()

    @app.route("/health")
    def health():
        """Health check endpoint for hosting providers."""
        return jsonify({"status": "ok"}), 200

    @app.route("/")
    def index():
        """Render the Pappu Singhara Shop homepage."""
        db = get_db()
        categories = db.execute(
            "SELECT id, name, name_hi, slug, description, image_url FROM categories ORDER BY id ASC"
        ).fetchall()
        featured_foods = db.execute(
            """
            SELECT f.id, f.name, f.name_hi, f.description, f.price, f.image_url,
                   f.prep_time_mins, c.name AS category_name, c.slug AS category_slug
            FROM foods f
            JOIN categories c ON f.category_id = c.id
            WHERE f.is_available = 1 AND f.is_featured = 1
            ORDER BY f.id ASC
            """
        ).fetchall()
        return render_template(
            "index.html",
            categories=categories,
            featured_foods=featured_foods,
        )

    @app.route("/menu")
    def menu():
        """Render the full menu page with optional category and search filtering."""
        db = get_db()
        active_category = request.args.get("category", "").strip()
        search_query = request.args.get("q", "").strip()

        categories = db.execute(
            "SELECT id, name, name_hi, slug, description FROM categories ORDER BY id ASC"
        ).fetchall()

        query = """
            SELECT f.id, f.name, f.name_hi, f.description, f.price, f.image_url,
                   f.prep_time_mins, c.name AS category_name, c.name_hi AS category_name_hi,
                   c.slug AS category_slug
            FROM foods f
            JOIN categories c ON f.category_id = c.id
            WHERE f.is_available = 1
        """
        params = []

        if active_category:
            query += " AND c.slug = ?"
            params.append(active_category)

        if search_query:
            query += " AND (f.name LIKE ? OR f.name_hi LIKE ? OR f.description LIKE ?)"
            like_term = f"%{search_query}%"
            params.extend([like_term, like_term, like_term])

        query += " ORDER BY c.id ASC, f.id ASC"
        foods = db.execute(query, params).fetchall()

        return render_template(
            "menu.html",
            categories=categories,
            foods=foods,
            active_category=active_category,
            search_query=search_query,
        )

    @app.route("/checkout")
    def checkout():
        """Render the checkout page."""
        return render_template("checkout.html")

    @app.route("/api/orders", methods=["POST"])
    def create_order():
        """Validate customer info, verify food prices in SQLite, and save the order."""
        data = request.get_json(silent=True) or {}

        customer_name = (data.get("customer_name") or "").strip()
        phone = (data.get("phone") or "").strip()
        delivery_address = (data.get("delivery_address") or "").strip()
        payment_method = (data.get("payment_method") or "Cash on Delivery").strip()
        notes = (data.get("notes") or "").strip()
        items = data.get("items") or []

        # Server-side input validation
        if len(customer_name) < 2:
            return jsonify({"error": "Please enter your full name (at least 2 characters)."}), 400

        digits_only = re.sub(r"\D", "", phone)
        if len(digits_only) < 10 or len(digits_only) > 13:
            return jsonify({"error": "Please enter a valid 10-digit mobile number."}), 400

        if len(delivery_address) < 5:
            return jsonify({"error": "Please enter a complete delivery address in Jharia/Dhanbad."}), 400

        allowed_payments = {"Cash on Delivery", "UPI / QR at Delivery", "Pay at Shop Pickup"}
        if payment_method not in allowed_payments:
            return jsonify({"error": "Invalid payment method selected."}), 400

        if not isinstance(items, list) or len(items) == 0:
            return jsonify({"error": "Your cart is empty. Please add items before placing an order."}), 400

        db = get_db()
        verified_items = []
        total_amount = 0.0

        for item in items:
            try:
                food_id = int(item.get("id"))
                quantity = int(item.get("quantity"))
            except (TypeError, ValueError):
                return jsonify({"error": "Invalid item or quantity in cart."}), 400

            if quantity <= 0 or quantity > 100:
                return jsonify({"error": "Item quantity must be between 1 and 100."}), 400

            food = db.execute(
                "SELECT id, name, name_hi, price, is_available FROM foods WHERE id = ?",
                (food_id,),
            ).fetchone()

            if not food or not food["is_available"]:
                return jsonify({"error": f"Item ID {food_id} is currently unavailable."}), 400

            unit_price = float(food["price"])
            total_amount += unit_price * quantity
            verified_items.append(
                {
                    "food_id": food["id"],
                    "quantity": quantity,
                    "unit_price": unit_price,
                }
            )

        order_number = f"PSS-{datetime.now().strftime('%Y%m%d')}-{secrets.token_hex(2).upper()}"

        cursor = db.execute(
            """
            INSERT INTO orders (
                order_number, user_id, customer_name, total_amount, status,
                delivery_address, phone, payment_method, notes
            )
            VALUES (?, NULL, ?, ?, 'pending', ?, ?, ?, ?)
            """,
            (
                order_number,
                customer_name,
                round(total_amount, 2),
                delivery_address,
                digits_only,
                payment_method,
                notes,
            ),
        )
        order_id = cursor.lastrowid

        db.executemany(
            """
            INSERT INTO order_items (order_id, food_id, quantity, unit_price)
            VALUES (?, ?, ?, ?)
            """,
            [(order_id, i["food_id"], i["quantity"], i["unit_price"]) for i in verified_items],
        )
        db.commit()

        return (
            jsonify(
                {
                    "success": True,
                    "order_number": order_number,
                    "total_amount": round(total_amount, 2),
                    "redirect_url": url_for("order_confirmation", order_number=order_number),
                }
            ),
            201,
        )

    @app.route("/order-confirmation/<order_number>")
    def order_confirmation(order_number):
        """Display the order confirmation page for a placed order."""
        db = get_db()
        order = db.execute(
            """
            SELECT id, order_number, customer_name, total_amount, status,
                   delivery_address, phone, payment_method, notes, created_at
            FROM orders
            WHERE order_number = ?
            """,
            (order_number,),
        ).fetchone()

        if not order:
            return render_template("order_confirmation.html", order=None, items=[]), 404

        items = db.execute(
            """
            SELECT oi.quantity, oi.unit_price, f.name, f.name_hi
            FROM order_items oi
            JOIN foods f ON oi.food_id = f.id
            WHERE oi.order_id = ?
            """,
            (order["id"],),
        ).fetchall()

        return render_template("order_confirmation.html", order=order, items=items)

    @app.route("/track-order", methods=["GET", "POST"])
    def track_order():
        """Verify order number and mobile number, then display order status timeline."""
        order_number = ""
        phone = ""
        error = None
        order = None
        items = []

        if request.method == "POST":
            order_number = (request.form.get("order_number") or "").strip().upper()
            phone = (request.form.get("phone") or "").strip()
        else:
            order_number = (request.args.get("order_number") or "").strip().upper()
            phone = (request.args.get("phone") or "").strip()

        if order_number or phone:
            digits = re.sub(r"\D", "", phone)
            if not order_number:
                error = "Please enter your order number."
            elif len(digits) < 10:
                error = "Please enter your 10-digit mobile number."
            else:
                db = get_db()
                candidate = db.execute(
                    """
                    SELECT id, order_number, customer_name, total_amount, status,
                           delivery_address, phone, payment_method, notes, created_at, updated_at
                    FROM orders
                    WHERE UPPER(order_number) = ?
                    """,
                    (order_number,),
                ).fetchone()

                if not candidate or candidate["phone"][-10:] != digits[-10:]:
                    error = "No matching order found. Please check your order number and mobile number."
                else:
                    order = candidate
                    items = db.execute(
                        """
                        SELECT oi.quantity, oi.unit_price, f.name, f.name_hi
                        FROM order_items oi
                        JOIN foods f ON oi.food_id = f.id
                        WHERE oi.order_id = ?
                        """,
                        (order["id"],),
                    ).fetchall()

        timeline_steps = [
            ("pending", "Pending", "Order received"),
            ("confirmed", "Confirmed", "Accepted by shop"),
            ("preparing", "Preparing", "Freshly cooking"),
            ("ready_for_pickup", "Ready for Pickup", "Packed & hot"),
            ("out_for_delivery", "Out for Delivery", "On the way"),
            ("delivered", "Delivered", "Enjoy your meal!"),
        ]

        return render_template(
            "track_order.html",
            order_number=order_number,
            phone=phone,
            error=error,
            order=order,
            items=items,
            timeline_steps=timeline_steps,
        )

    return app


app = create_app()

if __name__ == "__main__":
    app.run(debug=Config.DEBUG)
