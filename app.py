"""Mess Ordering: a small Flask + SQLite college mess ordering app."""
import os
import re
import secrets
import sqlite3
from datetime import datetime
from decimal import Decimal, InvalidOperation
from functools import wraps

from flask import Flask, abort, flash, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "development-only-change-this-key")
APP_ENV = os.environ.get("APP_ENV", "development")
if APP_ENV == "production":
    if app.config["SECRET_KEY"] == "development-only-change-this-key":
        raise RuntimeError("Set a private SECRET_KEY before starting in production.")
    admin_password = os.environ.get("MESS_ADMIN_PASSWORD", "")
    if len(admin_password) < 12 or admin_password == "ChangeMe123!":
        raise RuntimeError("Set MESS_ADMIN_PASSWORD to a private password of at least 12 characters.")
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(app.root_path, "mess_ordering.db"))
CATEGORIES = ["Breakfast", "Lunch", "Snacks", "Dinner"]
STATUSES = ["Received", "Preparing", "Ready", "Completed"]
app.config["DATABASE_INITIALIZED"] = False


def connect_db():
    """Open a fresh SQLite connection for this request."""
    db = sqlite3.connect(DB_PATH)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


def init_db():
    """Create tables and demo data the first time the app starts."""
    with connect_db() as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS users (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            email TEXT NOT NULL UNIQUE, password_hash TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('student','staff'))
        );
        CREATE TABLE IF NOT EXISTS menu_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL,
            description TEXT NOT NULL DEFAULT '', category TEXT NOT NULL,
            price REAL NOT NULL CHECK(price >= 0), image_url TEXT NOT NULL DEFAULT '',
            is_available INTEGER NOT NULL DEFAULT 1, is_visible INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS orders (
            id INTEGER PRIMARY KEY AUTOINCREMENT, token_number TEXT NOT NULL UNIQUE,
            user_id INTEGER NOT NULL REFERENCES users(id), pickup_time TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'Received', total REAL NOT NULL,
            created_at TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS order_items (
            id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL REFERENCES orders(id),
            menu_item_id INTEGER REFERENCES menu_items(id), item_name TEXT NOT NULL,
            quantity INTEGER NOT NULL CHECK(quantity > 0), unit_price REAL NOT NULL
        );
        """)
        staff_email = os.environ.get("MESS_ADMIN_EMAIL", "admin@mess.local").strip().lower()
        staff_password = os.environ.get("MESS_ADMIN_PASSWORD", "ChangeMe123!")
        db.execute("INSERT OR IGNORE INTO users(name,email,password_hash,role) VALUES(?,?,?,'staff')",
                   ("Mess Admin", staff_email, generate_password_hash(staff_password)))
        if db.execute("SELECT COUNT(*) FROM menu_items").fetchone()[0] == 0:
            demo = [
                ("Idli & Sambar", "Soft, cloud-like idlis with fresh sambar and coconut chutney.", "Breakfast", 35, "https://images.unsplash.com/photo-1741376509109-e9edd6f24f5f?auto=format&fit=crop&w=900&q=85"),
                ("Masala Dosa", "Golden crisp dosa with potato masala, sambar, and chutney.", "Breakfast", 55, "https://images.unsplash.com/photo-1743615467204-8fdaa85ff2db?auto=format&fit=crop&w=900&q=85"),
                ("Veg Thali", "A homestyle spread of rice, dal, sabzi, roti, and salad.", "Lunch", 90, "https://images.unsplash.com/photo-1794468507547-1c193172d3c2?auto=format&fit=crop&w=900&q=85"),
                ("Paneer Rice Bowl", "Warm, spiced paneer curry over fragrant rice.", "Lunch", 85, "https://images.unsplash.com/photo-1789991894901-440c1f00edb3?auto=format&fit=crop&w=900&q=85"),
                ("Samosa (2 pcs)", "Golden, flaky pastry filled with potato and peas.", "Snacks", 25, "https://images.unsplash.com/photo-1772729996007-40bad08b3c40?auto=format&fit=crop&w=900&q=85"),
                ("Masala Chai", "A warm cup of house-brewed, slow-simmered spiced tea.", "Snacks", 15, "https://images.unsplash.com/photo-1762708156343-26472227daeb?auto=format&fit=crop&w=900&q=85"),
                ("Dal Khichdi", "Slow-cooked rice and lentils finished with a warm tadka, served with curd.", "Dinner", 70, "https://images.unsplash.com/photo-1789994405563-b372d9a270c2?auto=format&fit=crop&w=900&q=85"),
                ("Roti & Mixed Veg", "Fresh whole-wheat rotis with seasonal, homestyle vegetables.", "Dinner", 65, "https://images.unsplash.com/photo-1789991894901-440c1f00edb3?auto=format&fit=crop&w=900&q=85"),
            ]
            db.executemany("INSERT INTO menu_items(name,description,category,price,image_url) VALUES(?,?,?,?,?)", demo)
        # Refresh only the built-in demo dishes so existing databases also get the new photos.
        # A staff member's custom image URL is kept as-is.
        demo_photos = {
            "Idli & Sambar": "https://images.unsplash.com/photo-1741376509109-e9edd6f24f5f?auto=format&fit=crop&w=900&q=85",
            "Masala Dosa": "https://images.unsplash.com/photo-1743615467204-8fdaa85ff2db?auto=format&fit=crop&w=900&q=85",
            "Veg Thali": "https://images.unsplash.com/photo-1794468507547-1c193172d3c2?auto=format&fit=crop&w=900&q=85",
            "Paneer Rice Bowl": "https://images.unsplash.com/photo-1789991894901-440c1f00edb3?auto=format&fit=crop&w=900&q=85",
            "Samosa (2 pcs)": "https://images.unsplash.com/photo-1772729996007-40bad08b3c40?auto=format&fit=crop&w=900&q=85",
            "Masala Chai": "https://images.unsplash.com/photo-1762708156343-26472227daeb?auto=format&fit=crop&w=900&q=85",
            "Dal Khichdi": "https://images.unsplash.com/photo-1789994405563-b372d9a270c2?auto=format&fit=crop&w=900&q=85",
            "Roti & Mixed Veg": "https://images.unsplash.com/photo-1789991894901-440c1f00edb3?auto=format&fit=crop&w=900&q=85",
        }
        db.executemany("UPDATE menu_items SET image_url=? WHERE name=? AND image_url=''",
                       [(image, name) for name, image in demo_photos.items()])
    app.config["DATABASE_INITIALIZED"] = True


@app.before_request
def ensure_db():
    if not app.config["DATABASE_INITIALIZED"]:
        init_db()


@app.context_processor
def common_template_data():
    return {"cart_count": sum(session.get("cart", {}).values()) if session.get("cart") else 0,
            "current_user": session.get("user")}


def login_required(role=None):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            user = session.get("user")
            if not user:
                flash("Please log in to continue.", "error")
                return redirect(url_for("login"))
            if role and user["role"] != role:
                abort(403)
            return view(*args, **kwargs)
        return wrapped
    return decorator


def money(value):
    return f"₹{float(value):.2f}"


@app.template_filter("money")
def money_filter(value):
    return money(value)


@app.route("/")
def index():
    db = connect_db()
    items = db.execute("SELECT * FROM menu_items WHERE is_visible=1 ORDER BY CASE category WHEN 'Breakfast' THEN 1 WHEN 'Lunch' THEN 2 WHEN 'Snacks' THEN 3 ELSE 4 END, name").fetchall()
    db.close()
    grouped = {category: [item for item in items if item["category"] == category] for category in CATEGORIES}
    return render_template("menu.html", grouped=grouped, categories=CATEGORIES)


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        if len(name) < 2:
            flash("Please enter your full name (at least 2 characters).", "error")
        elif not re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email):
            flash("Enter a valid college email address.", "error")
        elif len(password) < 8:
            flash("Use a password with at least 8 characters.", "error")
        else:
            try:
                with connect_db() as db:
                    db.execute("INSERT INTO users(name,email,password_hash,role) VALUES(?,?,?,'student')",
                               (name, email, generate_password_hash(password)))
                flash("Account created. You can now log in.", "success")
                return redirect(url_for("login"))
            except sqlite3.IntegrityError:
                flash("That email already has an account. Try logging in.", "error")
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        password = request.form.get("password", "")
        with connect_db() as db:
            user = db.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if not email or not password:
            flash("Enter both your email and password.", "error")
        elif not user or not check_password_hash(user["password_hash"], password):
            flash("Email or password is incorrect.", "error")
        else:
            session.clear()
            session["user"] = {"id": user["id"], "name": user["name"], "email": user["email"], "role": user["role"]}
            session["cart"] = {}
            flash(f"Welcome back, {user['name']}!", "success")
            return redirect(url_for("staff_dashboard" if user["role"] == "staff" else "index"))
    return render_template("login.html")


@app.route("/logout", methods=["POST"])
def logout():
    session.clear()
    flash("You are now logged out.", "success")
    return redirect(url_for("index"))


def cart_details():
    cart = session.get("cart", {})
    if not cart:
        return [], 0.0
    ids = [int(i) for i in cart]
    marks = ",".join("?" for _ in ids)
    with connect_db() as db:
        items = db.execute(f"SELECT * FROM menu_items WHERE id IN ({marks}) AND is_visible=1", ids).fetchall()
    lines, subtotal = [], 0.0
    for item in items:
        quantity = max(0, min(99, int(cart.get(str(item["id"]), 0))))
        line_total = round(item["price"] * quantity, 2)
        subtotal += line_total
        lines.append({"item": item, "quantity": quantity, "line_total": line_total})
    return lines, round(subtotal, 2)


@app.route("/cart", methods=["GET", "POST"])
def cart():
    if request.method == "POST":
        cart_data = session.get("cart", {})
        try:
            item_id = int(request.form.get("item_id", ""))
            quantity = int(request.form.get("quantity", "0"))
        except ValueError:
            flash("That cart update was not valid.", "error")
            return redirect(url_for("cart"))
        with connect_db() as db:
            item = db.execute("SELECT * FROM menu_items WHERE id=? AND is_visible=1", (item_id,)).fetchone()
        if not item:
            flash("Menu item not found.", "error")
        elif quantity < 0 or quantity > 99:
            flash("Quantity must be between 0 and 99.", "error")
        elif quantity and not item["is_available"]:
            flash("That item is currently unavailable.", "error")
        elif request.form.get("remove") == "1" or quantity == 0:
            cart_data.pop(str(item_id), None)
            session["cart"] = cart_data
            flash("Item removed from your cart.", "success")
        else:
            cart_data[str(item_id)] = quantity
            session["cart"] = cart_data
            flash("Cart updated.", "success")
        return redirect(url_for("cart"))
    lines, subtotal = cart_details()
    return render_template("cart.html", lines=lines, subtotal=subtotal)


@app.post("/cart/add/<int:item_id>")
def add_to_cart(item_id):
    with connect_db() as db:
        item = db.execute("SELECT * FROM menu_items WHERE id=? AND is_visible=1", (item_id,)).fetchone()
    if not item or not item["is_available"]:
        flash("That item is currently unavailable.", "error")
    else:
        data = session.get("cart", {})
        data[str(item_id)] = min(99, int(data.get(str(item_id), 0)) + 1)
        session["cart"] = data
        flash(f"{item['name']} added to your cart.", "success")
    return redirect(request.referrer or url_for("index"))


@app.route("/checkout", methods=["GET", "POST"])
@login_required("student")
def checkout():
    lines, total = cart_details()
    if not lines:
        flash("Your cart is empty. Add something from the menu first.", "error")
        return redirect(url_for("index"))
    if request.method == "POST":
        pickup = request.form.get("pickup_time", "").strip()
        if not pickup or len(pickup) > 30:
            flash("Choose a pickup time so the kitchen knows when to prepare your order.", "error")
            return render_template("checkout.html", lines=lines, total=total)
        # Re-read current prices and availability so browser data cannot change the total.
        cart_data = session.get("cart", {})
        ids = [int(i) for i in cart_data]
        marks = ",".join("?" for _ in ids)
        try:
            with connect_db() as db:
                fresh = db.execute(f"SELECT * FROM menu_items WHERE id IN ({marks}) AND is_visible=1", ids).fetchall()
                if len(fresh) != len(ids) or any(not row["is_available"] for row in fresh):
                    flash("One or more cart items are no longer available. Please review your cart.", "error")
                    return redirect(url_for("cart"))
                fresh_total = round(sum(row["price"] * int(cart_data[str(row["id"])]) for row in fresh), 2)
                token = secrets.token_hex(3).upper()
                while db.execute("SELECT 1 FROM orders WHERE token_number=?", (token,)).fetchone():
                    token = secrets.token_hex(3).upper()
                cursor = db.execute("INSERT INTO orders(token_number,user_id,pickup_time,status,total,created_at) VALUES(?,?,?,'Received',?,?)",
                                    (token, session["user"]["id"], pickup, fresh_total, datetime.now().strftime("%Y-%m-%d %H:%M:%S")))
                for row in fresh:
                    db.execute("INSERT INTO order_items(order_id,menu_item_id,item_name,quantity,unit_price) VALUES(?,?,?,?,?)",
                               (cursor.lastrowid, row["id"], row["name"], int(cart_data[str(row["id"])]), row["price"]))
            session["cart"] = {}
            flash("Order placed! Pay at the mess counter when you pick it up.", "success")
            return redirect(url_for("order_detail", order_id=cursor.lastrowid))
        except (ValueError, InvalidOperation, sqlite3.Error):
            flash("We couldn't place that order. Please try again.", "error")
            return redirect(url_for("cart"))
    return render_template("checkout.html", lines=lines, total=total)


@app.route("/orders")
@login_required("student")
def order_history():
    with connect_db() as db:
        orders = db.execute("SELECT * FROM orders WHERE user_id=? ORDER BY created_at DESC", (session["user"]["id"],)).fetchall()
    return render_template("orders.html", orders=orders)


@app.route("/orders/<int:order_id>")
@login_required("student")
def order_detail(order_id):
    with connect_db() as db:
        order = db.execute("SELECT * FROM orders WHERE id=? AND user_id=?", (order_id, session["user"]["id"])).fetchone()
        if not order:
            abort(404)
        items = db.execute("SELECT * FROM order_items WHERE order_id=?", (order_id,)).fetchall()
    return render_template("order_detail.html", order=order, items=items)


@app.post("/orders/<int:order_id>/cancel")
@login_required("student")
def cancel_order(order_id):
    with connect_db() as db:
        order = db.execute("SELECT * FROM orders WHERE id=? AND user_id=?", (order_id, session["user"]["id"])).fetchone()
        if not order:
            abort(404)
        if order["status"] != "Received":
            flash("This order can no longer be cancelled because preparation has started.", "error")
        else:
            db.execute("UPDATE orders SET status='Completed' WHERE id=?", (order_id,))
            flash("Order cancelled.", "success")
    return redirect(url_for("order_detail", order_id=order_id))


@app.route("/staff")
@login_required("staff")
def staff_dashboard():
    with connect_db() as db:
        orders = db.execute("SELECT o.*,u.name AS student_name FROM orders o JOIN users u ON u.id=o.user_id WHERE o.status!='Completed' ORDER BY o.created_at ASC").fetchall()
        lines = {o["id"]: db.execute("SELECT * FROM order_items WHERE order_id=?", (o["id"],)).fetchall() for o in orders}
        stats = db.execute("SELECT COUNT(*) AS count, COALESCE(SUM(total),0) AS sales FROM orders WHERE date(created_at)=date('now','localtime') AND status!='Completed'").fetchone()
    return render_template("staff_dashboard.html", orders=orders, lines=lines, stats=stats, statuses=STATUSES)


@app.post("/staff/orders/<int:order_id>/status")
@login_required("staff")
def update_status(order_id):
    status = request.form.get("status", "")
    with connect_db() as db:
        order = db.execute("SELECT status FROM orders WHERE id=?", (order_id,)).fetchone()
        if not order:
            abort(404)
        current_index = STATUSES.index(order["status"]) if order["status"] in STATUSES else 0
        if status not in STATUSES or STATUSES.index(status) != current_index + 1:
            flash("Choose the next order status in sequence.", "error")
        else:
            db.execute("UPDATE orders SET status=? WHERE id=?", (status, order_id))
            flash(f"Order status changed to {status}.", "success")
    return redirect(url_for("staff_dashboard"))


@app.route("/staff/menu", methods=["GET", "POST"])
@login_required("staff")
def staff_menu():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        category = request.form.get("category", "")
        image_url = request.form.get("image_url", "").strip()
        try:
            price = Decimal(request.form.get("price", ""))
            if not price.is_finite() or price < 0 or price > 100000:
                raise InvalidOperation
        except (InvalidOperation, ValueError):
            flash("Enter a valid price between ₹0 and ₹100,000.", "error")
            return redirect(url_for("staff_menu"))
        if not name or category not in CATEGORIES:
            flash("Add an item name and choose a valid meal category.", "error")
        elif len(image_url) > 500 or (image_url and not image_url.startswith(("https://", "http://"))):
            flash("Image link must be an http or https URL.", "error")
        else:
            with connect_db() as db:
                db.execute("INSERT INTO menu_items(name,description,category,price,image_url) VALUES(?,?,?,?,?)",
                           (name, description, category, float(price), image_url))
            flash(f"{name} added to the menu.", "success")
        return redirect(url_for("staff_menu"))
    with connect_db() as db:
        items = db.execute("SELECT * FROM menu_items ORDER BY is_visible DESC,category,name").fetchall()
    return render_template("staff_menu.html", items=items, categories=CATEGORIES)


@app.post("/staff/menu/<int:item_id>/edit")
@login_required("staff")
def edit_menu_item(item_id):
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    category = request.form.get("category", "")
    image_url = request.form.get("image_url", "").strip()
    try:
        price = Decimal(request.form.get("price", ""))
        if not price.is_finite() or price < 0 or price > 100000:
            raise InvalidOperation
    except (InvalidOperation, ValueError):
        flash("Enter a valid price between ₹0 and ₹100,000.", "error")
        return redirect(url_for("staff_menu"))
    if not name or category not in CATEGORIES or (image_url and not image_url.startswith(("https://", "http://"))):
        flash("Check the item name, category, and image URL.", "error")
    else:
        with connect_db() as db:
            db.execute("UPDATE menu_items SET name=?,description=?,category=?,price=?,image_url=? WHERE id=?",
                       (name, description, category, float(price), image_url, item_id))
        flash("Menu item updated.", "success")
    return redirect(url_for("staff_menu"))


@app.post("/staff/menu/<int:item_id>/toggle")
@login_required("staff")
def toggle_menu_item(item_id):
    action = request.form.get("action")
    column = "is_visible" if action == "visibility" else "is_available" if action == "availability" else None
    if not column:
        abort(400)
    with connect_db() as db:
        db.execute(f"UPDATE menu_items SET {column}=1-{column} WHERE id=?", (item_id,))
    flash("Menu item setting updated.", "success")
    return redirect(url_for("staff_menu"))


@app.errorhandler(403)
def forbidden(_error):
    return render_template("error.html", code=403, message="This page is for mess staff."), 403


@app.errorhandler(404)
def not_found(_error):
    return render_template("error.html", code=404, message="We couldn't find that page or order."), 404


if __name__ == "__main__":
    init_db()
    app.run(host=os.environ.get("HOST", "127.0.0.1"), port=int(os.environ.get("PORT", "5000")),
            debug=os.environ.get("FLASK_DEBUG") == "1")
