import os
import sqlite3
from flask import g
from werkzeug.security import generate_password_hash
from config import Config


def get_db():
    """Return a SQLite connection for the current request, creating one if needed."""
    if "db" not in g:
        os.makedirs(os.path.dirname(Config.DATABASE_PATH), exist_ok=True)
        g.db = sqlite3.connect(Config.DATABASE_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(exception=None):
    """Close the database connection at the end of the request."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


def _ensure_column(db, table_name, column_name, column_def):
    """Add a column to an existing table if it does not already exist."""
    cols = [row[1] for row in db.execute(f"PRAGMA table_info({table_name})").fetchall()]
    if column_name not in cols:
        db.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def}")


def init_db():
    """Create initial database tables if they do not exist."""
    db = get_db()
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            full_name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            phone TEXT,
            address TEXT,
            role TEXT NOT NULL DEFAULT 'customer' CHECK(role IN ('customer', 'admin')),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS categories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            name_hi TEXT DEFAULT '',
            slug TEXT NOT NULL UNIQUE,
            description TEXT,
            image_url TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS foods (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            category_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            name_hi TEXT DEFAULT '',
            description TEXT,
            price REAL NOT NULL CHECK(price >= 0),
            image_url TEXT,
            is_available INTEGER NOT NULL DEFAULT 1,
            is_featured INTEGER NOT NULL DEFAULT 0,
            prep_time_mins INTEGER DEFAULT 15,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE CASCADE
        );

        CREATE TABLE IF NOT EXISTS admins (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT NOT NULL UNIQUE,
            password_hash TEXT NOT NULL,
            full_name TEXT NOT NULL DEFAULT 'Shop Admin',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS login_attempts (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            ip_address TEXT NOT NULL,
            attempted_at REAL NOT NULL
        );

        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_number TEXT UNIQUE,
            user_id INTEGER,
            customer_name TEXT NOT NULL DEFAULT '',
            total_amount REAL NOT NULL CHECK(total_amount >= 0),
            status TEXT NOT NULL DEFAULT 'pending'
                CHECK(status IN ('pending', 'confirmed', 'preparing', 'ready_for_pickup', 'out_for_delivery', 'delivered', 'cancelled')),
            delivery_address TEXT NOT NULL,
            phone TEXT NOT NULL,
            payment_method TEXT NOT NULL DEFAULT 'Cash on Delivery',
            notes TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
        );

        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            food_id INTEGER NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0),
            unit_price REAL NOT NULL CHECK(unit_price >= 0),
            FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
            FOREIGN KEY (food_id) REFERENCES foods(id) ON DELETE RESTRICT
        );
        """
    )
    _ensure_column(db, "categories", "name_hi", "TEXT DEFAULT ''")
    _ensure_column(db, "foods", "name_hi", "TEXT DEFAULT ''")

    # Migrate Phase 1 orders table if user_id was NOT NULL
    order_cols = db.execute("PRAGMA table_info(orders)").fetchall()
    user_id_col = next((c for c in order_cols if c[1] == "user_id"), None)
    if user_id_col and user_id_col[3] == 1:
        db.execute("DROP TABLE IF EXISTS order_items")
        db.execute("DROP TABLE IF EXISTS orders")
        db.executescript(
            """
            CREATE TABLE orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_number TEXT UNIQUE,
                user_id INTEGER,
                customer_name TEXT NOT NULL DEFAULT '',
                total_amount REAL NOT NULL CHECK(total_amount >= 0),
                status TEXT NOT NULL DEFAULT 'pending'
                    CHECK(status IN ('pending', 'confirmed', 'preparing', 'out_for_delivery', 'delivered', 'cancelled')),
                delivery_address TEXT NOT NULL,
                phone TEXT NOT NULL,
                payment_method TEXT NOT NULL DEFAULT 'Cash on Delivery',
                notes TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
            );

            CREATE TABLE order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                food_id INTEGER NOT NULL,
                quantity INTEGER NOT NULL CHECK(quantity > 0),
                unit_price REAL NOT NULL CHECK(unit_price >= 0),
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                FOREIGN KEY (food_id) REFERENCES foods(id) ON DELETE RESTRICT
            );
            """
        )
    else:
        _ensure_column(db, "orders", "order_number", "TEXT")
        _ensure_column(db, "orders", "customer_name", "TEXT DEFAULT ''")
        _ensure_column(db, "orders", "payment_method", "TEXT DEFAULT 'Cash on Delivery'")

        # Ensure orders.status CHECK constraint includes 'ready_for_pickup'
        orders_sql = db.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='orders'"
        ).fetchone()
        if orders_sql and "ready_for_pickup" not in (orders_sql["sql"] or ""):
            db.execute("PRAGMA foreign_keys = OFF")
            db.executescript(
                """
                ALTER TABLE orders RENAME TO orders_old;
                CREATE TABLE orders (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_number TEXT UNIQUE,
                    user_id INTEGER,
                    customer_name TEXT NOT NULL DEFAULT '',
                    total_amount REAL NOT NULL CHECK(total_amount >= 0),
                    status TEXT NOT NULL DEFAULT 'pending'
                        CHECK(status IN ('pending', 'confirmed', 'preparing', 'ready_for_pickup', 'out_for_delivery', 'delivered', 'cancelled')),
                    delivery_address TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    payment_method TEXT NOT NULL DEFAULT 'Cash on Delivery',
                    notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL
                );
                INSERT INTO orders (id, order_number, user_id, customer_name, total_amount, status, delivery_address, phone, payment_method, notes, created_at, updated_at)
                SELECT id, order_number, user_id, customer_name, total_amount, status, delivery_address, phone, payment_method, notes, created_at, updated_at FROM orders_old;
                DROP TABLE orders_old;
                """
            )
            db.execute("PRAGMA foreign_keys = ON")

        # Fix order_items FK if SQLite renamed it to orders_old
        oi_sql = db.execute(
            "SELECT sql FROM sqlite_master WHERE type='table' AND name='order_items'"
        ).fetchone()
        if oi_sql and "orders_old" in (oi_sql["sql"] or ""):
            db.execute("PRAGMA foreign_keys = OFF")
            db.executescript(
                """
                ALTER TABLE order_items RENAME TO order_items_old;
                CREATE TABLE order_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    order_id INTEGER NOT NULL,
                    food_id INTEGER NOT NULL,
                    quantity INTEGER NOT NULL CHECK(quantity > 0),
                    unit_price REAL NOT NULL CHECK(unit_price >= 0),
                    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                    FOREIGN KEY (food_id) REFERENCES foods(id) ON DELETE RESTRICT
                );
                INSERT INTO order_items (id, order_id, food_id, quantity, unit_price)
                SELECT id, order_id, food_id, quantity, unit_price FROM order_items_old;
                DROP TABLE order_items_old;
                """
            )
            db.execute("PRAGMA foreign_keys = ON")
    # Seed default admin if none exists
    admin_count = db.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
    if admin_count == 0:
        db.execute(
            "INSERT INTO admins (username, password_hash, full_name) VALUES (?, ?, ?)",
            ("admin", generate_password_hash("pappu123"), "Pappu Singhara Admin"),
        )
    db.commit()


def seed_initial_data():
    """Seed Pappu Singhara Shop categories and traditional Indian snacks/sweets."""
    db = get_db()
    existing_samosa = db.execute(
        "SELECT id FROM categories WHERE slug = 'samosa'"
    ).fetchone()
    if existing_samosa:
        return

    # Replace any legacy Phase 1 generic data if present
    db.execute("DELETE FROM order_items")
    db.execute("DELETE FROM foods")
    db.execute("DELETE FROM categories")

    categories = [
        (
            "Samosa",
            "समोसा",
            "samosa",
            "Crispy golden triangles stuffed with spiced potato & peas, served with tangy chutney.",
            "https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=800&q=80",
        ),
        (
            "Kachori",
            "कचौड़ी",
            "kachori",
            "Flaky, puffed deep-fried kachoris filled with roasted sattu, moong dal, or spiced veggies.",
            "https://images.unsplash.com/photo-1606491956689-2ea866880c84?auto=format&fit=crop&w=800&q=80",
        ),
        (
            "Special Snacks",
            "स्पेशल नाश्ता",
            "special-snacks",
            "Jharia's favorite evening namkeen — Radhaballabhi, Aloo Chop, Bread Chop & Vegetable Chop.",
            "https://images.unsplash.com/photo-1589301760014-d929f3979dbc?auto=format&fit=crop&w=800&q=80",
        ),
        (
            "Sweets",
            "मिठाइयाँ",
            "sweets",
            "Pure desi ghee jalebi, spongy rasgulla, rich kala jamun, and traditional pedakiya.",
            "https://images.unsplash.com/photo-1666190092159-3171cf0fbb12?auto=format&fit=crop&w=800&q=80",
        ),
    ]
    db.executemany(
        "INSERT INTO categories (name, name_hi, slug, description, image_url) VALUES (?, ?, ?, ?, ?)",
        categories,
    )

    cat_map = {
        row["slug"]: row["id"]
        for row in db.execute("SELECT id, slug FROM categories").fetchall()
    }

    foods = [
        # Samosa
        (
            cat_map["samosa"],
            "Regular Samosa",
            "रेगुलर समोसा",
            "Classic crispy pastry filled with spiced mashed potatoes, green peas, and roasted coriander.",
            15.0,
            "https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=800&q=80",
            1,
            1,
            10,
        ),
        (
            cat_map["samosa"],
            "Singhara",
            "सिंघाड़ा",
            "Our signature Jharia-style Singhara with crunchy peanuts, ginger, and aromatic panch phoron.",
            20.0,
            "https://images.unsplash.com/photo-1626777552726-4a6b54c97e46?auto=format&fit=crop&w=800&q=80",
            1,
            1,
            10,
        ),
        # Kachori
        (
            cat_map["kachori"],
            "Sattu Kachori",
            "सत्तू कचौड़ी",
            "Authentic Bihari-Jharkhandi kachori stuffed with spiced roasted gram flour, ajwain, and pickle masala.",
            25.0,
            "https://images.unsplash.com/photo-1606491956689-2ea866880c84?auto=format&fit=crop&w=800&q=80",
            1,
            1,
            12,
        ),
        (
            cat_map["kachori"],
            "Moong Dal Kachori",
            "मूंग दाल कचौड़ी",
            "Flaky khasta kachori filled with slow-roasted moong dal, hing, and fennel seeds.",
            25.0,
            "https://images.unsplash.com/photo-1630383249896-424e482df921?auto=format&fit=crop&w=800&q=80",
            1,
            0,
            12,
        ),
        (
            cat_map["kachori"],
            "Vegetable Kachori",
            "वेजिटेबल कचौड़ी",
            "Crispy golden kachori stuffed with finely minced seasonal vegetables and mild garam masala.",
            25.0,
            "https://images.unsplash.com/photo-1589301760014-d929f3979dbc?auto=format&fit=crop&w=800&q=80",
            1,
            0,
            12,
        ),
        # Special Snacks
        (
            cat_map["special-snacks"],
            "Radhaballabhi",
            "राधाबल्लभी",
            "Soft, puffed urad-dal stuffed poori served hot with flavorful aloo dum.",
            30.0,
            "https://images.unsplash.com/photo-1567188040759-fb8a883dc6d8?auto=format&fit=crop&w=800&q=80",
            1,
            1,
            15,
        ),
        (
            cat_map["special-snacks"],
            "Aloo Chop",
            "आलू चॉप",
            "Spiced potato patties coated in crisp besan batter, fried golden and served with green chutney.",
            20.0,
            "https://images.unsplash.com/photo-1601050690117-94f5f6fa8bd7?auto=format&fit=crop&w=800&q=80",
            1,
            0,
            10,
        ),
        (
            cat_map["special-snacks"],
            "Bread Chop",
            "ब्रेड चॉप",
            "Crispy besan-crusted bread triangles stuffed with masala potato filling.",
            25.0,
            "https://images.unsplash.com/photo-1626132647523-66f5bf380027?auto=format&fit=crop&w=800&q=80",
            1,
            0,
            10,
        ),
        (
            cat_map["special-snacks"],
            "Vegetable Chop",
            "वेजिटेबल चॉप",
            "Crunchy beetroot, carrot, and potato croquette coated in golden breadcrumbs.",
            25.0,
            "https://images.unsplash.com/photo-1565557623262-b51c2513a641?auto=format&fit=crop&w=800&q=80",
            1,
            0,
            12,
        ),
        # Sweets
        (
            cat_map["sweets"],
            "Jalebi",
            "जलेबी",
            "Hot, crisp, saffron-infused spirals soaked in warm cardamom sugar syrup.",
            40.0,
            "https://images.unsplash.com/photo-1666190092159-3171cf0fbb12?auto=format&fit=crop&w=800&q=80",
            1,
            1,
            10,
        ),
        (
            cat_map["sweets"],
            "Rasgulla",
            "रसगुल्ला",
            "Soft, spongy chhena dumplings poached in light, fragrant rose-cardamom syrup.",
            25.0,
            "https://images.unsplash.com/photo-1605197161470-5d2a9af0ac7e?auto=format&fit=crop&w=800&q=80",
            1,
            0,
            5,
        ),
        (
            cat_map["sweets"],
            "Kala Jamun",
            "काला जामुन",
            "Rich caramelized khoya dumplings with a pistachio-cardamom center.",
            30.0,
            "https://images.unsplash.com/photo-1666190092689-e3968aa0c32c?auto=format&fit=crop&w=800&q=80",
            1,
            0,
            5,
        ),
        (
            cat_map["sweets"],
            "Pedakiya",
            "पेड़किया",
            "Traditional Jharkhandi festive gujiya filled with roasted khoya, coconut, and dry fruits.",
            35.0,
            "https://images.unsplash.com/photo-1601050690597-df0568f70950?auto=format&fit=crop&w=800&q=80",
            1,
            0,
            10,
        ),
    ]
    db.executemany(
        """
        INSERT INTO foods (
            category_id, name, name_hi, description, price, image_url, is_available, is_featured, prep_time_mins
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        foods,
    )
    # Seed default admin if none exists
    admin_count = db.execute("SELECT COUNT(*) FROM admins").fetchone()[0]
    if admin_count == 0:
        db.execute(
            "INSERT INTO admins (username, password_hash, full_name) VALUES (?, ?, ?)",
            ("admin", generate_password_hash("pappu123"), "Pappu Singhara Admin"),
        )
    db.commit()
