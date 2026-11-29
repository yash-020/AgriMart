import os
import sqlite3
import urllib.request
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import libsql

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "agri_mart_secret_key_change_in_production")

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "agri_mart.db")
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "webp", "gif"}
app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

_db_initialized = False


def _is_vercel():
    return bool(os.environ.get("VERCEL"))


def allowed_file(filename):
    return "." in filename and filename.rsplit(".", 1)[1].lower() in ALLOWED_EXTENSIONS


def get_db_connection():
    url = os.environ.get("TURSO_DATABASE_URL", "").strip()
    token = os.environ.get("TURSO_AUTH_TOKEN", "").strip()

    if url:
        if token:
            return libsql.connect(url, auth_token=token)
        return libsql.connect(url)

    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def _rows_to_dicts(cursor, rows):
    if not rows or not getattr(cursor, "description", None):
        return rows
    columns = [col[0] for col in cursor.description]
    result = []
    for row in rows:
        if isinstance(row, sqlite3.Row) or isinstance(row, dict):
            result.append(row)
        else:
            result.append(dict(zip(columns, row)))
    return result


def fetch_one(cursor, query, params=()):
    cursor.execute(query, params)
    row = cursor.fetchone()
    if row is None:
        return None
    converted = _rows_to_dicts(cursor, [row])
    return converted[0] if converted else None


def fetch_all(cursor, query, params=()):
    cursor.execute(query, params)
    rows = cursor.fetchall()
    return _rows_to_dicts(cursor, rows)

def ensure_default_product_images():
    if _is_vercel():
        return
    os.makedirs(UPLOAD_FOLDER, exist_ok=True)
    defaults = {
        "tomatoes.jpg": "https://images.unsplash.com/photo-1546470427-227c7369a9b4?auto=format&fit=crop&w=600&q=80",
        "mangoes.jpg": "https://images.unsplash.com/photo-1553279768-865429fa0078?auto=format&fit=crop&w=600&q=80",
        "rice.jpg": "https://images.unsplash.com/photo-1586201375761-83865001e31c?auto=format&fit=crop&w=600&q=80",
        "wheat_seeds.jpg": "https://images.unsplash.com/photo-1574323347407-f5e1ad6d020b?auto=format&fit=crop&w=600&q=80",
        "fertilizer.jpg": "https://images.unsplash.com/photo-1625246333195-78d9c38ad449?auto=format&fit=crop&w=600&q=80",
        "onions.jpg": "https://images.unsplash.com/photo-1508747703725-719777637510?auto=format&fit=crop&w=600&q=80",
        "potatoes.jpg": "https://images.unsplash.com/photo-1518977676601-b53f82aba655?auto=format&fit=crop&w=600&q=80",
        "carrots.jpg": "https://images.unsplash.com/photo-1598170845058-32b9d6a5da37?auto=format&fit=crop&w=600&q=80",
        "spinach.jpg": "https://images.unsplash.com/photo-1576045057995-568f588f82fb?auto=format&fit=crop&w=600&q=80",
        "bananas.jpg": "https://images.unsplash.com/photo-1571771894821-ce9b6c11b08e?auto=format&fit=crop&w=600&q=80",
        "pomegranates.jpg": "https://images.unsplash.com/photo-1615485290382-441e4d049cb5?auto=format&fit=crop&w=600&q=80",
        "apples.jpg": "https://images.unsplash.com/photo-1560806887-1e4cd0b6cbd6?auto=format&fit=crop&w=600&q=80",
        "toor_dal.jpg": "https://images.unsplash.com/photo-1585996746425-d222477090f3?auto=format&fit=crop&w=600&q=80",
        "corn_seeds.jpg": "https://images.unsplash.com/photo-1551754655-cd27e38d2076?auto=format&fit=crop&w=600&q=80",
        "sunflower_seeds.jpg": "https://images.unsplash.com/photo-1597848212624-a19eb35e2651?auto=format&fit=crop&w=600&q=80",
        "neem_fertilizer.jpg": "https://images.unsplash.com/photo-1416879595882-3373a0480b5b?auto=format&fit=crop&w=600&q=80",
        "bio_npk.jpg": "https://images.unsplash.com/photo-1464226184884-fa280b87c399?auto=format&fit=crop&w=600&q=80",
        "grapes.jpg": "https://images.unsplash.com/photo-1537640538966-79f369143f8f?auto=format&fit=crop&w=600&q=80",
    }
    for fname, url in defaults.items():
        fpath = os.path.join(UPLOAD_FOLDER, fname)
        if not os.path.exists(fpath):
            try:
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=6) as resp, open(fpath, "wb") as out:
                    out.write(resp.read())
            except Exception:
                pass


def ensure_tables_if_not_present(conn=None):
    own_conn = conn is None
    if own_conn:
        conn = get_db_connection()

    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            email TEXT UNIQUE NOT NULL,
            password TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('customer', 'admin')),
            phone TEXT,
            address TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS products (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            stock INTEGER NOT NULL,
            unit TEXT DEFAULT 'kg',
            image TEXT DEFAULT '',
            description TEXT
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            customer_id INTEGER NOT NULL,
            customer_name TEXT NOT NULL,
            shipping_address TEXT NOT NULL,
            phone TEXT NOT NULL,
            total_amount REAL NOT NULL,
            payment_method TEXT DEFAULT 'Cash on Delivery (COD)',
            payment_details TEXT DEFAULT '',
            status TEXT DEFAULT 'Placed',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (customer_id) REFERENCES users (id)
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            order_id INTEGER NOT NULL,
            product_id INTEGER NOT NULL,
            product_name TEXT NOT NULL,
            product_image TEXT DEFAULT '',
            quantity INTEGER NOT NULL,
            price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders (id),
            FOREIGN KEY (product_id) REFERENCES products (id)
        )
    """)

    try:
        cols = [row[1] for row in cursor.execute("PRAGMA table_info(products)").fetchall()]
        if "image" not in cols:
            cursor.execute("ALTER TABLE products ADD COLUMN image TEXT DEFAULT ''")

        order_cols = [row[1] for row in cursor.execute("PRAGMA table_info(orders)").fetchall()]
        if "payment_method" not in order_cols:
            cursor.execute("ALTER TABLE orders ADD COLUMN payment_method TEXT DEFAULT 'Cash on Delivery (COD)'")
        if "payment_details" not in order_cols:
            cursor.execute("ALTER TABLE orders ADD COLUMN payment_details TEXT DEFAULT ''")

        item_cols = [row[1] for row in cursor.execute("PRAGMA table_info(order_items)").fetchall()]
        if "product_image" not in item_cols:
            cursor.execute("ALTER TABLE order_items ADD COLUMN product_image TEXT DEFAULT ''")
    except Exception:
        pass

    admin = cursor.execute("SELECT id FROM users WHERE email = ?", ("admin@agrimart.com",)).fetchone()
    if not admin:
        cursor.execute(
            "INSERT INTO users (name, email, password, role, phone, address) VALUES (?, ?, ?, ?, ?, ?)",
            ("Agri-Mart Admin", "admin@agrimart.com", generate_password_hash("admin123"), "admin", "9999999999", "Head Office"),
        )

    prod_count = cursor.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    if prod_count == 0:
        sample_products = [
            ("Fresh Organic Tomatoes", "Vegetables", 35.0, 120, "kg", "uploads/tomatoes.jpg", "Farm-fresh red tomatoes grown without synthetic pesticides."),
            ("Alphonso Mangoes", "Fruits", 450.0, 50, "dozen", "uploads/mangoes.jpg", "Sweet, naturally ripened Ratnagiri Alphonso mangoes."),
            ("Basmati Rice (Aged)", "Grains", 95.0, 200, "kg", "uploads/rice.jpg", "Long-grain aromatic basmati rice directly from harvest."),
            ("Hybrid Wheat Seeds", "Seeds", 60.0, 150, "kg", "uploads/wheat_seeds.jpg", "High-yield disease-resistant certified wheat seeds."),
            ("Vermicompost Organic Fertilizer", "Fertilizers", 250.0, 80, "bag", "uploads/fertilizer.jpg", "100% organic nutrient-rich soil conditioner (10 kg bag)."),
            ("Red Onions (Nashik)", "Vegetables", 28.0, 300, "kg", "uploads/onions.jpg", "Freshly harvested quality red onions."),
            ("Farm Fresh Potatoes", "Vegetables", 24.0, 250, "kg", "uploads/potatoes.jpg", "Clean, grade-A farm potatoes ideal for daily cooking."),
            ("Organic Red Carrots", "Vegetables", 42.0, 110, "kg", "uploads/carrots.jpg", "Crunchy, sweet farm-harvested red carrots."),
            ("Fresh Green Spinach (Palak)", "Vegetables", 20.0, 90, "kg", "uploads/spinach.jpg", "Tender leafy green spinach harvested early morning."),
            ("Robusta Bananas", "Fruits", 48.0, 140, "dozen", "uploads/bananas.jpg", "Naturally ripened farm-fresh bananas."),
            ("Bhagwa Pomegranates", "Fruits", 130.0, 95, "kg", "uploads/pomegranates.jpg", "Juicy ruby-red pomegranates directly from orchards."),
            ("Kashmiri Royal Apples", "Fruits", 160.0, 85, "kg", "uploads/apples.jpg", "Crisp, sweet orchard-picked apples."),
            ("Green Seedless Grapes (Nashik)", "Fruits", 75.0, 110, "kg", "uploads/grapes.jpg", "Fresh export-quality green seedless grapes."),
            ("Unpolished Toor Dal", "Grains", 135.0, 180, "kg", "uploads/toor_dal.jpg", "Protein-rich farm-processed unpolished pigeon peas."),
            ("Sweet Corn Hybrid Seeds", "Seeds", 180.0, 70, "kg", "uploads/corn_seeds.jpg", "High-germination hybrid maize/corn seeds for sowing."),
            ("High-Oil Sunflower Seeds", "Seeds", 140.0, 65, "kg", "uploads/sunflower_seeds.jpg", "Certified sunflower seeds for high crop yield."),
            ("Neem Cake Organic Fertilizer", "Fertilizers", 320.0, 75, "bag", "uploads/neem_fertilizer.jpg", "Natural pest-repellent organic neem manure (15 kg bag)."),
            ("Bio-NPK Liquid Fertilizer", "Fertilizers", 290.0, 60, "liter", "uploads/bio_npk.jpg", "Eco-friendly microbial NPK nutrient booster for crops."),
        ]
        for prod in sample_products:
            cursor.execute(
                "INSERT INTO products (name, category, price, stock, unit, image, description) VALUES (?, ?, ?, ?, ?, ?, ?)",
                prod,
            )

    if own_conn:
        conn.commit()
        conn.close()


def init_db():
    ensure_default_product_images()
    ensure_tables_if_not_present()


@app.before_request
def _init_db_once():
    global _db_initialized
    if not _db_initialized:
        ensure_default_product_images()
        ensure_tables_if_not_present()
        _db_initialized = True


def save_uploaded_image(file_storage):
    if _is_vercel():
        return ""
    if file_storage and file_storage.filename and allowed_file(file_storage.filename):
        os.makedirs(UPLOAD_FOLDER, exist_ok=True)
        safe_name = secure_filename(file_storage.filename)
        file_storage.save(os.path.join(UPLOAD_FOLDER, safe_name))
        return f"uploads/{safe_name}"
    return ""
def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("user_role") != "admin":
            flash("Admin login required to access this page.", "error")
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return decorated_function


def customer_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if session.get("user_role") != "customer":
            flash("Please login as a customer to view your profile.", "error")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function


@app.context_processor
def inject_logged_in_customer():
    profile_user = None
    if session.get("user_role") == "customer" and session.get("user_id"):
        conn = get_db_connection()
        profile_user = conn.execute(
            "SELECT id, name, email, phone, address FROM users WHERE id = ?",
            (session["user_id"],),
        ).fetchone()
        conn.close()
    return {"logged_in_customer": profile_user}


def _render_marketplace():
    search = request.args.get("search", "").strip()
    category = request.args.get("category", "").strip()

    conn = get_db_connection()
    query = "SELECT * FROM products WHERE 1=1"
    params = []

    if category:
        query += " AND LOWER(category) = LOWER(?)"
        params.append(category)

    if search:
        query += " AND (LOWER(name) LIKE LOWER(?) OR LOWER(description) LIKE LOWER(?))"
        params.extend([f"%{search}%", f"%{search}%"])

    query += " ORDER BY id DESC"
    products = conn.execute(query, params).fetchall()
    conn.close()

    cart = session.get("cart", {})
    cart_count = sum(cart.values())

    return render_template(
        "index.html",
        products=products,
        cart_count=cart_count,
        search_query=search,
        selected_category=category,
    )


@app.route("/")
def index():
    if session.get("user_role") == "admin":
        return redirect(url_for("admin_dashboard"))
    if session.get("user_role") != "customer":
        return render_template("auth_landing.html")
    return _render_marketplace()


@app.route("/store")
def store():
    if session.get("user_role") != "customer" and session.get("user_role") != "admin":
        flash("Please login or register first to explore Agri-Mart.", "info")
        return redirect(url_for("index"))
    return _render_marketplace()


@app.route("/welcome")
@customer_required
def welcome():
    conn = get_db_connection()
    user = conn.execute(
        "SELECT id, name, email, phone, address FROM users WHERE id = ?",
        (session["user_id"],),
    ).fetchone()
    product_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    order_count = conn.execute(
        "SELECT COUNT(*) FROM orders WHERE customer_id = ?",
        (session["user_id"],),
    ).fetchone()[0]
    featured_products = conn.execute("SELECT * FROM products ORDER BY id DESC LIMIT 4").fetchall()
    conn.close()

    cart = session.get("cart", {})
    cart_count = sum(cart.values())

    return render_template(
        "welcome.html",
        user=user,
        product_count=product_count,
        order_count=order_count,
        featured_products=featured_products,
        cart_count=cart_count,
    )


@app.route("/product/<int:product_id>")
def product_detail(product_id):
    conn = get_db_connection()
    product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    if not product:
        conn.close()
        flash("Product not found.", "error")
        return redirect(url_for("index"))

    related_products = conn.execute(
        "SELECT * FROM products WHERE category = ? AND id != ? ORDER BY id DESC LIMIT 4",
        (product["category"], product_id),
    ).fetchall()
    conn.close()

    cart = session.get("cart", {})
    cart_count = sum(cart.values())

    return render_template(
        "product_detail.html",
        product=product,
        related_products=related_products,
        cart_count=cart_count,
    )


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()

        if not name or not email or not password:
            flash("Name, email, and password are required.", "error")
            return redirect(url_for("register"))

        conn = get_db_connection()
        cursor = conn.cursor()
        try:
            cursor.execute(
                "INSERT INTO users (name, email, password, role, phone, address) VALUES (?, ?, ?, 'customer', ?, ?)",
                (name, email, generate_password_hash(password), phone, address),
            )
            conn.commit()
            user = fetch_one(
                cursor,
                "SELECT * FROM users WHERE email = ? AND role = 'customer'",
                (email,),
            )
            if user:
                session["user_id"] = user["id"]
                session["user_name"] = user["name"]
                session["user_role"] = "customer"
                flash(f"Registration successful! Welcome to Agri-Mart, {user['name']}!", "success")
                return redirect(url_for("welcome"))
            flash("Registration successful! Please login.", "success")
            return redirect(url_for("login"))
        except Exception as exc:
            if "UNIQUE constraint failed" in str(exc) or isinstance(exc, sqlite3.IntegrityError):
                flash("This email is already registered.", "error")
                return redirect(url_for("register"))
            raise
        finally:
            conn.close()

    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM users WHERE email = ? AND role = 'customer'", (email,)
        ).fetchone()
        conn.close()

        if user and check_password_hash(user["password"], password):
            session["user_id"] = user["id"]
            session["user_name"] = user["name"]
            session["user_role"] = "customer"
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("welcome"))
        else:
            flash("Invalid customer email or password.", "error")
            return redirect(url_for("login"))

    return render_template("login.html")


@app.route("/profile", methods=["GET", "POST"])
@customer_required
def profile():
    conn = get_db_connection()
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        if not name:
            flash("Name cannot be empty.", "error")
            return redirect(url_for("profile"))

        conn.execute(
            "UPDATE users SET name = ?, phone = ?, address = ? WHERE id = ?",
            (name, phone, address, session["user_id"]),
        )
        conn.commit()
        session["user_name"] = name
        flash("Customer profile updated successfully!", "success")

    user = conn.execute(
        "SELECT id, name, email, phone, address FROM users WHERE id = ?",
        (session["user_id"],),
    ).fetchone()
    order_count = conn.execute(
        "SELECT COUNT(*) FROM orders WHERE customer_id = ?",
        (session["user_id"],),
    ).fetchone()[0]
    total_spent = conn.execute(
        "SELECT COALESCE(SUM(total_amount), 0) FROM orders WHERE customer_id = ?",
        (session["user_id"],),
    ).fetchone()[0]
    conn.close()

    return render_template(
        "profile.html",
        user=user,
        order_count=order_count,
        total_spent=round(total_spent, 2),
    )


@app.route("/profile/delete", methods=["POST"])
@customer_required
def delete_profile():
    user_id = session["user_id"]
    conn = get_db_connection()
    cursor = conn.cursor()
    try:
        order_ids = [row["id"] for row in cursor.execute("SELECT id FROM orders WHERE customer_id = ?", (user_id,)).fetchall()]
        for oid in order_ids:
            cursor.execute("DELETE FROM order_items WHERE order_id = ?", (oid,))
        cursor.execute("DELETE FROM orders WHERE customer_id = ?", (user_id,))
        cursor.execute("DELETE FROM users WHERE id = ? AND role = 'customer'", (user_id,))
        conn.commit()
    finally:
        conn.close()

    session.clear()
    flash("Your customer profile has been permanently deleted.", "info")
    return redirect(url_for("index"))


@app.route("/logout")
def logout():
    session.clear()
    flash("Logged out successfully.", "info")
    return redirect(url_for("index"))


@app.route("/admin")
def admin():
    if session.get("user_role") == "admin":
        return redirect(url_for("admin_dashboard"))

    return redirect(url_for("admin_login"))


@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")

        conn = get_db_connection()
        admin = conn.execute(
            "SELECT * FROM users WHERE email = ? AND role = 'admin'", (email,)
        ).fetchone()
        conn.close()

        if admin and check_password_hash(admin["password"], password):
            session["user_id"] = admin["id"]
            session["user_name"] = admin["name"]
            session["user_role"] = "admin"
            flash("Admin logged in successfully.", "success")
            return redirect(url_for("admin_dashboard"))
        else:
            flash("Invalid admin credentials.", "error")
            return redirect(url_for("admin_login"))

    return render_template("admin_login.html")


@app.route("/admin/dashboard")
@admin_required
def admin_dashboard():
    conn = get_db_connection()
    total_products = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
    total_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
    total_customers = conn.execute("SELECT COUNT(*) FROM users WHERE role = 'customer'").fetchone()[0]
    total_sales = conn.execute("SELECT COALESCE(SUM(total_amount), 0) FROM orders").fetchone()[0]

    products = conn.execute("SELECT * FROM products ORDER BY id DESC").fetchall()
    raw_orders = conn.execute("SELECT * FROM orders ORDER BY id DESC").fetchall()

    orders_with_items = []
    for o in raw_orders:
        items = conn.execute("SELECT * FROM order_items WHERE order_id = ?", (o["id"],)).fetchall()
        orders_with_items.append({"order": o, "items": items})

    customers = conn.execute(
        """
        SELECT
            u.id,
            u.name,
            u.email,
            u.phone,
            u.address,
            COUNT(o.id) AS order_count,
            COALESCE(SUM(o.total_amount), 0) AS total_spent
        FROM users u
        LEFT JOIN orders o ON o.customer_id = u.id
        WHERE u.role = 'customer'
        GROUP BY u.id
        ORDER BY u.id DESC
        """
    ).fetchall()
    conn.close()

    return render_template(
        "admin_dashboard.html",
        total_products=total_products,
        total_orders=total_orders,
        total_customers=total_customers,
        total_sales=round(total_sales, 2),
        products=products,
        orders=raw_orders,
        orders_with_items=orders_with_items,
        customers=customers,
    )


@app.route("/admin/products/add", methods=["GET", "POST"])
@admin_required
def add_product():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        unit = request.form.get("unit", "kg").strip()
        description = request.form.get("description", "").strip()
        image_url = request.form.get("image_url", "").strip()
        uploaded = save_uploaded_image(request.files.get("image_file"))
        image_path = uploaded or image_url

        try:
            price = float(request.form.get("price", 0))
            stock = int(request.form.get("stock", 0))
        except ValueError:
            flash("Invalid price or stock value.", "error")
            return redirect(url_for("add_product"))

        if not name or not category or price <= 0 or stock < 0:
            flash("Please provide valid product details.", "error")
            return redirect(url_for("add_product"))

        conn = get_db_connection()
        conn.execute(
            "INSERT INTO products (name, category, price, stock, unit, image, description) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (name, category, price, stock, unit, image_path, description),
        )
        conn.commit()
        conn.close()
        flash("Product added successfully!", "success")
        return redirect(url_for("admin_dashboard"))

    return render_template("product_form.html", action="Add", product=None)


@app.route("/admin/products/edit/<int:product_id>", methods=["GET", "POST"])
@admin_required
def edit_product(product_id):
    conn = get_db_connection()
    product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()

    if not product:
        conn.close()
        flash("Product not found.", "error")
        return redirect(url_for("admin_dashboard"))

    if request.method == "POST":
        name = request.form.get("name", "").strip()
        category = request.form.get("category", "").strip()
        unit = request.form.get("unit", "kg").strip()
        description = request.form.get("description", "").strip()
        image_url = request.form.get("image_url", "").strip()
        uploaded = save_uploaded_image(request.files.get("image_file"))
        image_path = uploaded or (image_url if image_url else (product["image"] or ""))

        try:
            price = float(request.form.get("price", 0))
            stock = int(request.form.get("stock", 0))
        except ValueError:
            conn.close()
            flash("Invalid price or stock value.", "error")
            return redirect(url_for("edit_product", product_id=product_id))

        conn.execute(
            """
            UPDATE products
            SET name = ?, category = ?, price = ?, stock = ?, unit = ?, image = ?, description = ?
            WHERE id = ?
            """,
            (name, category, price, stock, unit, image_path, description, product_id),
        )
        conn.commit()
        conn.close()
        flash("Product updated successfully!", "success")
        return redirect(url_for("admin_dashboard"))

    conn.close()
    return render_template("product_form.html", action="Edit", product=product)


@app.route("/admin/products/delete/<int:product_id>", methods=["POST"])
@admin_required
def delete_product(product_id):
    conn = get_db_connection()
    conn.execute("DELETE FROM products WHERE id = ?", (product_id,))
    conn.commit()
    conn.close()
    flash("Product deleted successfully.", "info")
    return redirect(url_for("admin_dashboard"))


@app.route("/cart/add/<int:product_id>", methods=["POST"])
def add_to_cart(product_id):
    try:
        qty = int(request.form.get("quantity", 1))
    except ValueError:
        qty = 1
    qty = max(1, qty)

    conn = get_db_connection()
    product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
    conn.close()

    if not product or product["stock"] < qty:
        flash("Requested quantity exceeds available stock.", "error")
        return redirect(url_for("index"))

    cart = session.get("cart", {})
    pid = str(product_id)
    new_qty = cart.get(pid, 0) + qty

    if new_qty > product["stock"]:
        flash(f"Only {product['stock']} {product['unit']} available in stock.", "error")
        return redirect(url_for("index"))

    cart[pid] = new_qty
    session["cart"] = cart
    flash(f"Added {qty} {product['unit']} of {product['name']} to cart.", "success")
    return redirect(url_for("index"))


@app.route("/cart/update/<int:product_id>", methods=["POST"])
def update_cart(product_id):
    try:
        qty = int(request.form.get("quantity", 1))
    except ValueError:
        qty = 1

    cart = session.get("cart", {})
    pid = str(product_id)

    if qty <= 0:
        cart.pop(pid, None)
    else:
        conn = get_db_connection()
        product = conn.execute("SELECT * FROM products WHERE id = ?", (product_id,)).fetchone()
        conn.close()
        if product and qty <= product["stock"]:
            cart[pid] = qty
        else:
            flash("Cannot exceed available stock.", "error")

    session["cart"] = cart
    return redirect(url_for("view_cart"))


@app.route("/cart/remove/<int:product_id>", methods=["POST"])
def remove_from_cart(product_id):
    cart = session.get("cart", {})
    cart.pop(str(product_id), None)
    session["cart"] = cart
    flash("Item removed from cart.", "info")
    return redirect(url_for("view_cart"))


@app.route("/cart")
def view_cart():
    cart = session.get("cart", {})
    items = []
    grand_total = 0.0

    if cart:
        conn = get_db_connection()
        for pid, qty in cart.items():
            product = conn.execute("SELECT * FROM products WHERE id = ?", (int(pid),)).fetchone()
            if product:
                subtotal = product["price"] * qty
                grand_total += subtotal
                items.append({
                    "product": product,
                    "quantity": qty,
                    "subtotal": round(subtotal, 2),
                })
        conn.close()

    return render_template("cart.html", items=items, grand_total=round(grand_total, 2))


@app.route("/checkout", methods=["GET", "POST"])
def checkout():
    if session.get("user_role") != "customer":
        flash("Please login as a customer to proceed to checkout.", "error")
        return redirect(url_for("login"))

    cart = session.get("cart", {})
    if not cart:
        flash("Your shopping cart is empty.", "error")
        return redirect(url_for("index"))

    conn = get_db_connection()
    user = conn.execute("SELECT * FROM users WHERE id = ?", (session["user_id"],)).fetchone()

    items = []
    grand_total = 0.0
    for pid, qty in cart.items():
        product = conn.execute("SELECT * FROM products WHERE id = ?", (int(pid),)).fetchone()
        if product:
            subtotal = product["price"] * qty
            grand_total += subtotal
            items.append({"product": product, "quantity": qty, "subtotal": round(subtotal, 2)})

    if request.method == "POST":
        customer_name = request.form.get("customer_name", "").strip()
        phone = request.form.get("phone", "").strip()
        shipping_address = request.form.get("shipping_address", "").strip()
        payment_method = request.form.get("payment_method", "Cash on Delivery (COD)").strip()
        payment_details = request.form.get("payment_details", "").strip()

        allowed_payments = {
            "Cash on Delivery (COD)",
            "UPI (GPay / PhonePe / Paytm)",
            "Debit / Credit Card",
            "Net Banking",
        }
        if payment_method not in allowed_payments:
            payment_method = "Cash on Delivery (COD)"

        if not customer_name or not phone or not shipping_address:
            conn.close()
            flash("Please fill in all delivery details.", "error")
            return redirect(url_for("checkout"))

        if payment_method != "Cash on Delivery (COD)" and not payment_details:
            conn.close()
            flash(f"Please enter your {payment_method} reference/details.", "error")
            return redirect(url_for("checkout"))

        cursor = conn.cursor()
        try:
            for item in items:
                p = cursor.execute("SELECT * FROM products WHERE id = ?", (item["product"]["id"],)).fetchone()
                if not p or p["stock"] < item["quantity"]:
                    conn.rollback()
                    conn.close()
                    flash(f"Insufficient stock for {item['product']['name']}.", "error")
                    return redirect(url_for("view_cart"))

            cursor.execute(
                """
                INSERT INTO orders (customer_id, customer_name, shipping_address, phone, total_amount, payment_method, payment_details, status)
                VALUES (?, ?, ?, ?, ?, ?, ?, 'Placed')
                """,
                (
                    session["user_id"],
                    customer_name,
                    shipping_address,
                    phone,
                    round(grand_total, 2),
                    payment_method,
                    payment_details,
                ),
            )
            order_id = cursor.lastrowid

            for item in items:
                cursor.execute(
                    """
                    INSERT INTO order_items (order_id, product_id, product_name, product_image, quantity, price)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        order_id,
                        item["product"]["id"],
                        item["product"]["name"],
                        item["product"]["image"] or "",
                        item["quantity"],
                        item["product"]["price"],
                    ),
                )
                cursor.execute(
                    "UPDATE products SET stock = stock - ? WHERE id = ?",
                    (item["quantity"], item["product"]["id"]),
                )

            conn.commit()
            session.pop("cart", None)
            conn.close()
            flash(f"Order #{order_id} placed successfully! Thank you for shopping with Agri-Mart.", "success")
            return redirect(url_for("my_orders"))
        except Exception:
            conn.rollback()
            conn.close()
            flash("Error placing order. Please try again.", "error")
            return redirect(url_for("checkout"))

    conn.close()
    return render_template("checkout.html", items=items, grand_total=round(grand_total, 2), user=user)


@app.route("/my-orders")
def my_orders():
    if session.get("user_role") != "customer":
        return redirect(url_for("login"))

    conn = get_db_connection()
    orders = conn.execute(
        "SELECT * FROM orders WHERE customer_id = ? ORDER BY id DESC", (session["user_id"],)
    ).fetchall()

    order_details = []
    for o in orders:
        items = conn.execute(
            "SELECT * FROM order_items WHERE order_id = ?", (o["id"],)
        ).fetchall()
        order_details.append({"order": o, "items": items})

    conn.close()
    return render_template("my_orders.html", order_details=order_details)


@app.route("/orders/cancel/<int:order_id>", methods=["POST"])
@customer_required
def cancel_order(order_id):
    conn = get_db_connection()
    cursor = conn.cursor()
    order = cursor.execute(
        "SELECT * FROM orders WHERE id = ? AND customer_id = ?",
        (order_id, session["user_id"]),
    ).fetchone()

    if not order:
        conn.close()
        flash("Order not found.", "error")
        return redirect(url_for("my_orders"))

    if order["status"] in ("Cancelled", "Delivered"):
        conn.close()
        flash(f"Order #{order_id} cannot be cancelled (Status: {order['status']}).", "error")
        return redirect(url_for("my_orders"))

    try:
        items = cursor.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
        for it in items:
            cursor.execute(
                "UPDATE products SET stock = stock + ? WHERE id = ?",
                (it["quantity"], it["product_id"]),
            )
        cursor.execute("UPDATE orders SET status = 'Cancelled' WHERE id = ?", (order_id,))
        conn.commit()
        flash(f"Order #{order_id} has been cancelled and product stock has been restored.", "info")
    except Exception:
        conn.rollback()
        flash("Could not cancel order. Please try again.", "error")
    finally:
        conn.close()

    return redirect(url_for("my_orders"))


@app.route("/admin/orders/status/<int:order_id>", methods=["POST"])
@admin_required
def admin_update_order_status(order_id):
    new_status = request.form.get("status", "").strip()
    if new_status not in ("Placed", "Shipped", "Delivered", "Cancelled"):
        flash("Invalid order status.", "error")
        return redirect(url_for("admin_dashboard"))

    conn = get_db_connection()
    cursor = conn.cursor()
    order = cursor.execute("SELECT * FROM orders WHERE id = ?", (order_id,)).fetchone()
    if not order:
        conn.close()
        flash("Order not found.", "error")
        return redirect(url_for("admin_dashboard"))

    old_status = order["status"]
    try:
        if new_status == "Cancelled" and old_status != "Cancelled":
            items = cursor.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
            for it in items:
                cursor.execute(
                    "UPDATE products SET stock = stock + ? WHERE id = ?",
                    (it["quantity"], it["product_id"]),
                )
        elif old_status == "Cancelled" and new_status != "Cancelled":
            items = cursor.execute("SELECT * FROM order_items WHERE order_id = ?", (order_id,)).fetchall()
            for it in items:
                cursor.execute(
                    "UPDATE products SET stock = MAX(0, stock - ?) WHERE id = ?",
                    (it["quantity"], it["product_id"]),
                )

        cursor.execute("UPDATE orders SET status = ? WHERE id = ?", (new_status, order_id))
        conn.commit()
        flash(f"Order #{order_id} status updated to {new_status}.", "success")
    except Exception:
        conn.rollback()
        flash("Failed to update order status.", "error")
    finally:
        conn.close()

    return redirect(url_for("admin_dashboard"))


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=80, debug=True)