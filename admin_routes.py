from functools import wraps
import os
import secrets
import time
from flask import (
    Blueprint,
    flash,
    jsonify,
    redirect,
    render_template,
    request,
    session,
    url_for,
)
from werkzeug.security import check_password_hash, generate_password_hash
from werkzeug.utils import secure_filename
from config import Config
from database import get_db

admin_bp = Blueprint("admin", __name__, url_prefix="/admin")

ALLOWED_ORDER_STATUSES = [
    ("pending", "Pending"),
    ("confirmed", "Confirmed"),
    ("preparing", "Preparing"),
    ("ready_for_pickup", "Ready for Pickup"),
    ("out_for_delivery", "Out for Delivery"),
    ("delivered", "Delivered"),
    ("cancelled", "Cancelled"),
]
ALLOWED_STATUS_KEYS = {s[0] for s in ALLOWED_ORDER_STATUSES}

# SQLite-backed login rate limiter
_MAX_LOGIN_ATTEMPTS = 5
_LOGIN_WINDOW_SECONDS = 900  # 15 minutes


def _is_rate_limited(ip_addr):
    cutoff = time.time() - _LOGIN_WINDOW_SECONDS
    db = get_db()
    db.execute("DELETE FROM login_attempts WHERE attempted_at < ?", (cutoff,))
    db.commit()
    count = db.execute(
        "SELECT COUNT(*) FROM login_attempts WHERE ip_address = ?", (ip_addr,)
    ).fetchone()[0]
    return count >= _MAX_LOGIN_ATTEMPTS


def _record_failed_login(ip_addr):
    db = get_db()
    db.execute(
        "INSERT INTO login_attempts (ip_address, attempted_at) VALUES (?, ?)",
        (ip_addr, time.time()),
    )
    db.commit()


def _clear_login_attempts(ip_addr):
    db = get_db()
    db.execute("DELETE FROM login_attempts WHERE ip_address = ?", (ip_addr,))
    db.commit()


def admin_required(view):
    """Protect admin routes so only authenticated admins can access them."""
    @wraps(view)
    def wrapped(*args, **kwargs):
        if not session.get("admin_id"):
            if request.path.startswith("/admin/api/"):
                return jsonify({"error": "Unauthorized"}), 401
            return redirect(url_for("admin.login"))
        return view(*args, **kwargs)
    return wrapped


def _allowed_image(filename):
    """Check if uploaded filename has an allowed image extension."""
    return (
        "." in filename
        and filename.rsplit(".", 1)[1].lower() in Config.ALLOWED_IMAGE_EXTENSIONS
    )


def _save_uploaded_image(file_storage):
    """Validate and save an uploaded food image, returning its static URL path."""
    if not file_storage or not file_storage.filename:
        return None, None
    if not _allowed_image(file_storage.filename):
        return None, "Invalid image format. Allowed: PNG, JPG, JPEG, WEBP."

    os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
    safe_name = secure_filename(file_storage.filename)
    unique_name = f"{secrets.token_hex(6)}_{safe_name}"
    save_path = os.path.join(Config.UPLOAD_FOLDER, unique_name)
    file_storage.save(save_path)
    return f"/static/uploads/foods/{unique_name}", None


@admin_bp.route("/login", methods=["GET", "POST"])
def login():
    """Admin login page and authentication handler."""
    if session.get("admin_id"):
        return redirect(url_for("admin.dashboard"))

    error = None
    if request.method == "POST":
        client_ip = request.remote_addr or "unknown"
        if _is_rate_limited(client_ip):
            return render_template(
                "admin_login.html",
                error="Too many failed login attempts. Please try again in 15 minutes.",
            ), 429

        username = (request.form.get("username") or "").strip()
        password = request.form.get("password") or ""

        if not username or not password:
            error = "Please enter both username and password."
        else:
            db = get_db()
            admin = db.execute(
                "SELECT id, username, password_hash, full_name FROM admins WHERE username = ?",
                (username,),
            ).fetchone()

            if admin and check_password_hash(admin["password_hash"], password):
                if Config.ENV == "production" and password == "pappu123":
                    error = "Default admin password is disabled in production. Please change it first."
                else:
                    _clear_login_attempts(client_ip)
                    session["admin_id"] = admin["id"]
                    session["admin_username"] = admin["username"]
                    session["admin_name"] = admin["full_name"]
                    return redirect(url_for("admin.dashboard"))
            else:
                _record_failed_login(client_ip)
                error = "Invalid username or password."

    return render_template("admin_login.html", error=error)


@admin_bp.route("/logout", methods=["GET", "POST"])
def logout():
    """Log out the current admin and clear admin session keys."""
    session.pop("admin_id", None)
    session.pop("admin_username", None)
    session.pop("admin_name", None)
    return redirect(url_for("admin.login"))


@admin_bp.route("/")
@admin_bp.route("/dashboard")
@admin_required
def dashboard():
    """Render the admin dashboard with statistics and sales chart data."""
    db = get_db()
    total_orders = db.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    total_revenue = db.execute(
        "SELECT COALESCE(SUM(total_amount), 0) FROM orders WHERE status = 'delivered'"
    ).fetchone()[0]
    todays_orders = db.execute(
        "SELECT COUNT(*) FROM orders WHERE DATE(created_at) = DATE('now', 'localtime')"
    ).fetchone()[0]
    total_foods = db.execute("SELECT COUNT(*) FROM foods").fetchone()[0]
    pending_orders = db.execute(
        "SELECT COUNT(*) FROM orders WHERE status = 'pending'"
    ).fetchone()[0]

    sales_rows = db.execute(
        """
        SELECT DATE(created_at) AS order_date,
               COALESCE(SUM(total_amount), 0) AS revenue,
               COUNT(*) AS order_count
        FROM orders
        WHERE status != 'cancelled'
        GROUP BY DATE(created_at)
        ORDER BY order_date ASC
        LIMIT 7
        """
    ).fetchall()

    chart_labels = [row["order_date"] for row in sales_rows]
    chart_revenue = [float(row["revenue"]) for row in sales_rows]

    recent_orders = db.execute(
        """
        SELECT order_number, customer_name, total_amount, status, created_at
        FROM orders
        ORDER BY id DESC
        LIMIT 5
        """
    ).fetchall()

    return render_template(
        "admin_dashboard.html",
        total_orders=total_orders,
        total_revenue=total_revenue,
        todays_orders=todays_orders,
        total_foods=total_foods,
        pending_orders=pending_orders,
        chart_labels=chart_labels,
        chart_revenue=chart_revenue,
        recent_orders=recent_orders,
    )


@admin_bp.route("/foods")
@admin_required
def foods():
    """List all food products with search and category filtering."""
    db = get_db()
    search_query = (request.args.get("q") or "").strip()
    category_filter = (request.args.get("category") or "").strip()

    categories = db.execute(
        "SELECT id, name, name_hi, slug FROM categories ORDER BY id ASC"
    ).fetchall()

    query = """
        SELECT f.id, f.category_id, f.name, f.name_hi, f.description,
               f.price, f.image_url, f.is_available, f.prep_time_mins,
               c.name AS category_name
        FROM foods f
        JOIN categories c ON f.category_id = c.id
        WHERE 1=1
    """
    params = []

    if category_filter:
        query += " AND c.slug = ?"
        params.append(category_filter)

    if search_query:
        query += " AND (f.name LIKE ? OR f.name_hi LIKE ?)"
        like_term = f"%{search_query}%"
        params.extend([like_term, like_term])

    query += " ORDER BY f.id DESC"
    food_list = db.execute(query, params).fetchall()

    return render_template(
        "admin_foods.html",
        foods=food_list,
        categories=categories,
        search_query=search_query,
        category_filter=category_filter,
    )


@admin_bp.route("/foods/add", methods=["POST"])
@admin_required
def add_food():
    """Add a new food product."""
    name = (request.form.get("name") or "").strip()
    name_hi = (request.form.get("name_hi") or "").strip()
    description = (request.form.get("description") or "").strip()
    is_available = 1 if request.form.get("is_available") == "on" else 0

    try:
        category_id = int(request.form.get("category_id"))
        price = float(request.form.get("price"))
    except (TypeError, ValueError):
        flash("Please provide a valid category and price.", "error")
        return redirect(url_for("admin.foods"))

    if not name or price < 0:
        flash("Product name and non-negative price are required.", "error")
        return redirect(url_for("admin.foods"))

    image_url, img_err = _save_uploaded_image(request.files.get("image"))
    if img_err:
        flash(img_err, "error")
        return redirect(url_for("admin.foods"))

    db = get_db()
    db.execute(
        """
        INSERT INTO foods (category_id, name, name_hi, description, price, image_url, is_available)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (category_id, name, name_hi, description, price, image_url or "", is_available),
    )
    db.commit()
    flash(f"Added '{name}' successfully.", "success")
    return redirect(url_for("admin.foods"))


@admin_bp.route("/foods/<int:food_id>/edit", methods=["POST"])
@admin_required
def edit_food(food_id):
    """Update an existing food product."""
    name = (request.form.get("name") or "").strip()
    name_hi = (request.form.get("name_hi") or "").strip()
    description = (request.form.get("description") or "").strip()
    is_available = 1 if request.form.get("is_available") == "on" else 0

    try:
        category_id = int(request.form.get("category_id"))
        price = float(request.form.get("price"))
    except (TypeError, ValueError):
        flash("Please provide a valid category and price.", "error")
        return redirect(url_for("admin.foods"))

    if not name or price < 0:
        flash("Product name and non-negative price are required.", "error")
        return redirect(url_for("admin.foods"))

    db = get_db()
    existing = db.execute("SELECT id, image_url FROM foods WHERE id = ?", (food_id,)).fetchone()
    if not existing:
        flash("Food item not found.", "error")
        return redirect(url_for("admin.foods"))

    new_image_url, img_err = _save_uploaded_image(request.files.get("image"))
    if img_err:
        flash(img_err, "error")
        return redirect(url_for("admin.foods"))

    final_image_url = new_image_url if new_image_url else existing["image_url"]

    db.execute(
        """
        UPDATE foods
        SET category_id = ?, name = ?, name_hi = ?, description = ?,
            price = ?, image_url = ?, is_available = ?
        WHERE id = ?
        """,
        (category_id, name, name_hi, description, price, final_image_url, is_available, food_id),
    )
    db.commit()
    flash(f"Updated '{name}' successfully.", "success")
    return redirect(url_for("admin.foods"))


@admin_bp.route("/foods/<int:food_id>/toggle", methods=["POST"])
@admin_required
def toggle_food_availability(food_id):
    """Toggle a food item's availability."""
    db = get_db()
    food = db.execute("SELECT id, is_available FROM foods WHERE id = ?", (food_id,)).fetchone()
    if not food:
        flash("Food item not found.", "error")
        return redirect(url_for("admin.foods"))

    new_state = 0 if food["is_available"] else 1
    db.execute("UPDATE foods SET is_available = ? WHERE id = ?", (new_state, food_id))
    db.commit()
    flash("Updated product availability.", "success")
    return redirect(url_for("admin.foods"))


@admin_bp.route("/foods/<int:food_id>/delete", methods=["POST"])
@admin_required
def delete_food(food_id):
    """Delete a food product if it has no linked order history."""
    db = get_db()
    linked = db.execute(
        "SELECT COUNT(*) FROM order_items WHERE food_id = ?", (food_id,)
    ).fetchone()[0]
    if linked > 0:
        flash("Cannot delete a product that appears in existing orders. Mark it unavailable instead.", "error")
        return redirect(url_for("admin.foods"))

    db.execute("DELETE FROM foods WHERE id = ?", (food_id,))
    db.commit()
    flash("Deleted product successfully.", "success")
    return redirect(url_for("admin.foods"))


@admin_bp.route("/orders")
@admin_required
def orders():
    """List all customer orders with itemized details and status controls."""
    db = get_db()
    status_filter = (request.args.get("status") or "").strip()
    search_query = (request.args.get("q") or "").strip()

    query = """
        SELECT id, order_number, customer_name, phone, delivery_address,
               total_amount, payment_method, status, notes, created_at
        FROM orders
        WHERE 1=1
    """
    params = []

    if status_filter and status_filter in ALLOWED_STATUS_KEYS:
        query += " AND status = ?"
        params.append(status_filter)

    if search_query:
        query += " AND (order_number LIKE ? OR customer_name LIKE ? OR phone LIKE ?)"
        like_term = f"%{search_query}%"
        params.extend([like_term, like_term, like_term])

    query += " ORDER BY id DESC"
    order_rows = db.execute(query, params).fetchall()

    orders_with_items = []
    for order in order_rows:
        items = db.execute(
            """
            SELECT oi.quantity, oi.unit_price, f.name, f.name_hi
            FROM order_items oi
            JOIN foods f ON oi.food_id = f.id
            WHERE oi.order_id = ?
            """,
            (order["id"],),
        ).fetchall()
        orders_with_items.append({"order": order, "items": items})

    return render_template(
        "admin_orders.html",
        orders_with_items=orders_with_items,
        statuses=ALLOWED_ORDER_STATUSES,
        status_filter=status_filter,
        search_query=search_query,
    )


@admin_bp.route("/orders/<int:order_id>/status", methods=["POST"])
@admin_required
def update_order_status(order_id):
    """Update an order's status."""
    new_status = (request.form.get("status") or "").strip()
    if new_status not in ALLOWED_STATUS_KEYS:
        flash("Invalid order status.", "error")
        return redirect(url_for("admin.orders"))

    db = get_db()
    db.execute(
        "UPDATE orders SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (new_status, order_id),
    )
    db.commit()
    flash("Order status updated.", "success")
    return redirect(url_for("admin.orders"))


@admin_bp.route("/change-password", methods=["GET", "POST"])
@admin_required
def change_password():
    """Allow authenticated admin to securely update their password."""
    if request.method == "POST":
        current_password = request.form.get("current_password") or ""
        new_password = request.form.get("new_password") or ""
        confirm_password = request.form.get("confirm_password") or ""

        if not current_password or not new_password or not confirm_password:
            flash("All password fields are required.", "error")
            return redirect(url_for("admin.change_password"))

        if len(new_password) < 6:
            flash("New password must be at least 6 characters long.", "error")
            return redirect(url_for("admin.change_password"))

        if new_password != confirm_password:
            flash("New password and confirm password do not match.", "error")
            return redirect(url_for("admin.change_password"))

        db = get_db()
        admin = db.execute(
            "SELECT id, password_hash FROM admins WHERE id = ?",
            (session["admin_id"],),
        ).fetchone()

        if not admin or not check_password_hash(admin["password_hash"], current_password):
            flash("Current password is incorrect.", "error")
            return redirect(url_for("admin.change_password"))

        db.execute(
            "UPDATE admins SET password_hash = ? WHERE id = ?",
            (generate_password_hash(new_password), admin["id"]),
        )
        db.commit()
        flash("Password updated successfully.", "success")
        return redirect(url_for("admin.change_password"))

    return render_template("admin_change_password.html")
