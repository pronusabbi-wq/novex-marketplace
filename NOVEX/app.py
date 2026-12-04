import os, sqlite3, secrets
from datetime import datetime
from functools import wraps
from flask import Flask, g, render_template, request, redirect, url_for, session, flash, abort
from werkzeug.security import generate_password_hash, check_password_hash

BASE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("NOVEX_DATABASE_PATH", os.path.join(BASE, "novex.db"))
app = Flask(__name__)
app.secret_key = os.environ.get("NOVEX_SECRET_KEY", "dev-only-change-this-secret")
app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024
app.config["SESSION_COOKIE_HTTPONLY"] = True
app.config["SESSION_COOKIE_SAMESITE"] = "Lax"
app.config["SESSION_COOKIE_SECURE"] = os.environ.get("NOVEX_HTTPS_ONLY", "0") == "1"

def db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db

@app.teardown_appcontext
def close_db(_=None):
    conn = g.pop("db", None)
    if conn is not None:
        conn.close()

def init_db():
    conn = sqlite3.connect(DB_PATH)
    conn.executescript("""
    CREATE TABLE IF NOT EXISTS users(
      id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT UNIQUE NOT NULL,
      password_hash TEXT NOT NULL, role TEXT NOT NULL DEFAULT 'customer',
      created_at TEXT NOT NULL
    );
    CREATE TABLE IF NOT EXISTS products(
      id INTEGER PRIMARY KEY AUTOINCREMENT, seller_id INTEGER, name TEXT NOT NULL,
      description TEXT DEFAULT '', category TEXT DEFAULT 'General', price REAL NOT NULL,
      stock INTEGER NOT NULL DEFAULT 0, sizes TEXT DEFAULT '', colors TEXT DEFAULT '',
      weight TEXT DEFAULT '', image_url TEXT DEFAULT '', tags TEXT DEFAULT '',
      active INTEGER NOT NULL DEFAULT 1, created_at TEXT NOT NULL,
      FOREIGN KEY(seller_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS orders(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, total REAL NOT NULL,
      payment_method TEXT NOT NULL, payment_status TEXT NOT NULL DEFAULT 'pending',
      status TEXT NOT NULL DEFAULT 'Processing', address TEXT NOT NULL, created_at TEXT NOT NULL,
      FOREIGN KEY(user_id) REFERENCES users(id)
    );
    CREATE TABLE IF NOT EXISTS order_items(
      id INTEGER PRIMARY KEY AUTOINCREMENT, order_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
      product_name TEXT NOT NULL, quantity INTEGER NOT NULL, unit_price REAL NOT NULL,
      selected_size TEXT DEFAULT '', selected_color TEXT DEFAULT '',
      FOREIGN KEY(order_id) REFERENCES orders(id), FOREIGN KEY(product_id) REFERENCES products(id)
    );
    CREATE TABLE IF NOT EXISTS reviews(
      id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
      rating INTEGER NOT NULL, body TEXT DEFAULT '', created_at TEXT NOT NULL,
      UNIQUE(user_id, product_id), FOREIGN KEY(user_id) REFERENCES users(id),
      FOREIGN KEY(product_id) REFERENCES products(id)
    );
    CREATE TABLE IF NOT EXISTS wishlist(
      user_id INTEGER NOT NULL, product_id INTEGER NOT NULL,
      PRIMARY KEY(user_id, product_id), FOREIGN KEY(user_id) REFERENCES users(id),
      FOREIGN KEY(product_id) REFERENCES products(id)
    );
    """)
    # Seed an admin only when no admin exists. Set credentials before first run.
    admin_email = os.environ.get("NOVEX_ADMIN_EMAIL", "admin@novex.local").lower()
    admin_password = os.environ.get("NOVEX_ADMIN_PASSWORD", "ChangeMe123!")
    cur = conn.execute("SELECT id FROM users WHERE role='admin' LIMIT 1")
    if not cur.fetchone():
        conn.execute("INSERT OR IGNORE INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                     ("NOVEX Admin", admin_email, generate_password_hash(admin_password), "admin", datetime.now().isoformat(timespec="seconds")))
    if conn.execute("SELECT COUNT(*) FROM products").fetchone()[0] == 0:
        samples = [
          ("Aurora Wireless Headphones","Immersive sound, soft cushions and all-day comfort.","Electronics",3490,18,"One size","Midnight,Silver","320 g","https://images.unsplash.com/photo-1505740420928-5e560c06d30e?w=900","audio wireless"),
          ("Nova Smart Watch","A clean everyday smartwatch with activity and notification features.","Electronics",5290,12,"S / M / L","Black,Blue","48 g","https://images.unsplash.com/photo-1523275335684-37898b6baf30?w=900","watch wearable"),
          ("Cloud Knit Sneakers","Lightweight everyday sneakers with a cushioned sole.","Fashion",2890,25,"39,40,41,42,43","White,Black","650 g","https://images.unsplash.com/photo-154 обув?w=900","shoes sneakers"),
          ("Studio Desk Lamp","Minimal desk lighting with a warm ambient glow.","Home",1790,30,"One size","White,Graphite","900 g","https://images.unsplash.com/photo-150")
        ]
        for row in samples[:3]:
            conn.execute("""INSERT INTO products(name,description,category,price,stock,sizes,colors,weight,image_url,tags,created_at)
            VALUES(?,?,?,?,?,?,?,?,?,?,?)""", (*row, datetime.now().isoformat(timespec="seconds")))
    conn.commit()
    conn.close()

def current_user():
    uid = session.get("user_id")
    return db().execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone() if uid else None

@app.context_processor
def inject_globals():
    return {"current_user": current_user(), "cart_count": sum(int(v.get("qty",1)) for v in session.get("cart",{}).values())}

def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not current_user():
            flash("Please sign in to continue.", "info")
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapped

def roles_required(*roles):
    def deco(fn):
        @wraps(fn)
        @login_required
        def wrapped(*args, **kwargs):
            if current_user()["role"] not in roles:
                abort(403)
            return fn(*args, **kwargs)
        return wrapped
    return deco

def product_rows(where="p.active=1", params=()):
    return db().execute(f"""SELECT p.*, u.name AS seller_name FROM products p
        LEFT JOIN users u ON p.seller_id=u.id WHERE {where} ORDER BY p.id DESC""", params).fetchall()

@app.route("/")
def home():
    products = product_rows()
    return render_template("home.html", products=products[:8])

@app.route("/shop")
def shop():
    q = request.args.get("q","").strip()
    category = request.args.get("category","").strip()
    sql, params = "p.active=1", []
    if q:
        sql += " AND (p.name LIKE ? OR p.description LIKE ? OR p.category LIKE ? OR p.tags LIKE ?)"
        params += [f"%{q}%"]*4
    if category:
        sql += " AND p.category=?"; params.append(category)
    products = product_rows(sql, params)
    categories = db().execute("SELECT DISTINCT category FROM products WHERE active=1 ORDER BY category").fetchall()
    suggestions = [p["name"] for p in products[:5]]
    return render_template("shop.html", products=products, categories=categories, q=q, selected_category=category, suggestions=suggestions)

@app.route("/product/<int:pid>", methods=["GET","POST"])
def product_detail(pid):
    product = db().execute("SELECT * FROM products WHERE id=? AND active=1",(pid,)).fetchone()
    if not product: abort(404)
    if request.method == "POST":
        if not current_user():
            return redirect(url_for("login"))
        rating = max(1,min(5,int(request.form.get("rating",5))))
        body = request.form.get("body","").strip()[:1000]
        db().execute("""INSERT INTO reviews(user_id,product_id,rating,body,created_at) VALUES(?,?,?,?,?)
          ON CONFLICT(user_id,product_id) DO UPDATE SET rating=excluded.rating,body=excluded.body""",
          (current_user()["id"],pid,rating,body,datetime.now().isoformat(timespec="seconds")))
        db().commit(); flash("Thanks for sharing your review.","success")
        return redirect(url_for("product_detail",pid=pid))
    reviews = db().execute("SELECT r.*,u.name FROM reviews r JOIN users u ON u.id=r.user_id WHERE product_id=? ORDER BY r.id DESC",(pid,)).fetchall()
    return render_template("product.html", product=product, reviews=reviews)

@app.post("/cart/add/<int:pid>")
def add_to_cart(pid):
    p = db().execute("SELECT id,name,price,stock,sizes,colors FROM products WHERE id=? AND active=1",(pid,)).fetchone()
    if not p: abort(404)
    qty = max(1,min(20,int(request.form.get("qty",1))))
    cart = session.get("cart",{})
    key = str(pid)
    cart[key] = {"qty":min(int(cart.get(key,{}).get("qty",0))+qty, int(p["stock"])), 
                 "size":request.form.get("size",""),"color":request.form.get("color","")}
    session["cart"] = cart
    flash(f"{p['name']} added to your bag.","success")
    return redirect(request.referrer or url_for("shop"))

@app.route("/bag")
def bag():
    cart = session.get("cart",{})
    items, total = [], 0
    for pid, data in cart.items():
        p = db().execute("SELECT * FROM products WHERE id=? AND active=1",(int(pid),)).fetchone()
        if p:
            qty = min(int(data.get("qty",1)),p["stock"])
            subtotal = qty*p["price"]; total += subtotal
            items.append({"product":p,"qty":qty,"subtotal":subtotal,"size":data.get("size",""),"color":data.get("color","")})
    return render_template("bag.html", items=items,total=total)

@app.post("/bag/remove/<int:pid>")
def remove_from_bag(pid):
    cart=session.get("cart",{}); cart.pop(str(pid),None); session["cart"]=cart
    return redirect(url_for("bag"))

@app.route("/checkout", methods=["GET","POST"])
@login_required
def checkout():
    cart=session.get("cart",{})
    if not cart:
        flash("Your bag is empty.","info"); return redirect(url_for("shop"))
    if request.method=="POST":
        address=request.form.get("address","").strip()
        method=request.form.get("payment_method","COD")
        if not address:
            flash("Please enter a delivery address.","error")
        elif method not in ("COD","bKash","Nagad","Rocket","SSLCommerz"):
            flash("Unsupported payment method.","error")
        else:
            valid=[]
            for pid,data in cart.items():
                p=db().execute("SELECT * FROM products WHERE id=? AND active=1",(int(pid),)).fetchone()
                if p and p["stock"]>=int(data["qty"]):
                    valid.append((p,int(data["qty"]),data))
            if not valid:
                flash("Items are unavailable or out of stock.","error")
            else:
                total=sum(p["price"]*qty for p,qty,_ in valid)
                cur=db().execute("INSERT INTO orders(user_id,total,payment_method,address,created_at) VALUES(?,?,?,?,?)",
                  (current_user()["id"],total,method,address,datetime.now().isoformat(timespec="seconds")))
                oid=cur.lastrowid
                for p,qty,data in valid:
                    db().execute("INSERT INTO order_items(order_id,product_id,product_name,quantity,unit_price,selected_size,selected_color) VALUES(?,?,?,?,?,?,?)",
                      (oid,p["id"],p["name"],qty,p["price"],data.get("size",""),data.get("color","")))
                    db().execute("UPDATE products SET stock=stock-? WHERE id=?",(qty,p["id"]))
                db().commit(); session["cart"]={}; flash(f"Order #{oid} placed. Payment remains pending until verified.","success")
                return redirect(url_for("orders"))
    return render_template("checkout.html")

@app.route("/register",methods=["GET","POST"])
def register():
    if request.method=="POST":
        name=request.form.get("name","").strip(); email=request.form.get("email","").strip().lower(); password=request.form.get("password","")
        if not name or "@" not in email or len(password)<8:
            flash("Enter a name, valid email and password with at least 8 characters.","error")
        else:
            try:
                db().execute("INSERT INTO users(name,email,password_hash,role,created_at) VALUES(?,?,?,?,?)",
                  (name,email,generate_password_hash(password),"customer",datetime.now().isoformat(timespec="seconds")))
                db().commit(); flash("Account created. Please sign in.","success"); return redirect(url_for("login"))
            except sqlite3.IntegrityError: flash("That email is already registered.","error")
    return render_template("auth.html", mode="register")

@app.route("/login",methods=["GET","POST"])
def login():
    if request.method=="POST":
        email=request.form.get("email","").strip().lower(); password=request.form.get("password","")
        user=db().execute("SELECT * FROM users WHERE email=?",(email,)).fetchone()
        if user and check_password_hash(user["password_hash"],password):
            session.clear(); session["user_id"]=user["id"]
            flash("Welcome back to NOVEX.","success")
            dest=request.args.get("next")
            return redirect(dest if dest and dest.startswith("/") else url_for("dashboard"))
        flash("Email or password is incorrect.","error")
    return render_template("auth.html",mode="login")

@app.get("/logout")
def logout():
    session.clear(); flash("You have been signed out.","info"); return redirect(url_for("home"))

@app.route("/dashboard")
@login_required
def dashboard():
    user=current_user()
    if user["role"]=="admin": return redirect(url_for("admin"))
    if user["role"]=="seller": return redirect(url_for("seller"))
    return render_template("dashboard.html", orders=db().execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC",(user["id"],)).fetchall())

@app.route("/profile",methods=["GET","POST"])
@login_required
def profile():
    if request.method=="POST":
        name=request.form.get("name","").strip()
        if name:
            db().execute("UPDATE users SET name=? WHERE id=?",(name,current_user()["id"])); db().commit()
            flash("Profile updated.","success"); return redirect(url_for("profile"))
    return render_template("profile.html")

@app.route("/wishlist")
@login_required
def wishlist():
    products=db().execute("""SELECT p.* FROM wishlist w JOIN products p ON p.id=w.product_id WHERE w.user_id=? AND p.active=1""",(current_user()["id"],)).fetchall()
    return render_template("wishlist.html",products=products)

@app.post("/wishlist/<int:pid>")
@login_required
def wishlist_toggle(pid):
    uid=current_user()["id"]
    exists=db().execute("SELECT 1 FROM wishlist WHERE user_id=? AND product_id=?",(uid,pid)).fetchone()
    if exists: db().execute("DELETE FROM wishlist WHERE user_id=? AND product_id=?",(uid,pid))
    else: db().execute("INSERT OR IGNORE INTO wishlist(user_id,product_id) VALUES(?,?)",(uid,pid))
    db().commit(); return redirect(request.referrer or url_for("wishlist"))

@app.route("/orders")
@login_required
def orders():
    rows=db().execute("SELECT * FROM orders WHERE user_id=? ORDER BY id DESC",(current_user()["id"],)).fetchall()
    return render_template("orders.html",orders=rows)

@app.route("/admin")
@roles_required("admin")
def admin():
    stats={
      "products":db().execute("SELECT COUNT(*) FROM products").fetchone()[0],
      "orders":db().execute("SELECT COUNT(*) FROM orders").fetchone()[0],
      "customers":db().execute("SELECT COUNT(*) FROM users WHERE role='customer'").fetchone()[0],
      "revenue":db().execute("SELECT COALESCE(SUM(total),0) FROM orders WHERE status='Delivered'").fetchone()[0]
    }
    products=product_rows("1=1")
    orders_rows=db().execute("SELECT o.*,u.name,u.email FROM orders o JOIN users u ON u.id=o.user_id ORDER BY o.id DESC LIMIT 30").fetchall()
    return render_template("admin.html",stats=stats,products=products,orders=orders_rows)

@app.route("/admin/product",methods=["GET","POST"])
@app.route("/admin/product/<int:pid>",methods=["GET","POST"])
@roles_required("admin","seller")
def product_edit(pid=None):
    existing=db().execute("SELECT * FROM products WHERE id=?",(pid,)).fetchone() if pid else None
    if existing and current_user()["role"]=="seller" and existing["seller_id"]!=current_user()["id"]: abort(403)
    if request.method=="POST":
        vals=[request.form.get("name","").strip(),request.form.get("description","").strip(),request.form.get("category","General").strip(),
              float(request.form.get("price",0)),int(request.form.get("stock",0)),request.form.get("sizes",""),request.form.get("colors",""),
              request.form.get("weight",""),request.form.get("image_url",""),request.form.get("tags","")]
        if not vals[0] or vals[3]<0 or vals[4]<0:
            flash("Product name, valid price and stock are required.","error")
        else:
            if existing:
                db().execute("""UPDATE products SET name=?,description=?,category=?,price=?,stock=?,sizes=?,colors=?,weight=?,image_url=?,tags=? WHERE id=?""",(*vals,pid))
            else:
                seller_id=current_user()["id"] if current_user()["role"]=="seller" else None
                db().execute("""INSERT INTO products(name,description,category,price,stock,sizes,colors,weight,image_url,tags,seller_id,created_at)
                  VALUES(?,?,?,?,?,?,?,?,?,?,?,?)""",(*vals,seller_id,datetime.now().isoformat(timespec="seconds")))
            db().commit(); flash("Product saved.","success")
            return redirect(url_for("admin") if current_user()["role"]=="admin" else url_for("seller"))
    return render_template("product_edit.html",product=existing)

@app.post("/admin/product/<int:pid>/delete")
@roles_required("admin")
def product_delete(pid):
    db().execute("UPDATE products SET active=0 WHERE id=?",(pid,)); db().commit()
    flash("Product hidden from the shop.","success"); return redirect(url_for("admin"))

@app.post("/admin/order/<int:oid>")
@roles_required("admin","seller")
def order_update(oid):
    status=request.form.get("status","Processing")
    allowed=["Processing","Seller confirmed","Packaging","Shipped","Out for delivery","Delivered","Cancelled"]
    if status not in allowed: abort(400)
    db().execute("UPDATE orders SET status=? WHERE id=?",(status,oid)); db().commit()
    flash("Order status updated.","success"); return redirect(url_for("admin") if current_user()["role"]=="admin" else url_for("seller"))

@app.route("/seller")
@roles_required("seller","admin")
def seller():
    uid=current_user()["id"]
    products=product_rows("p.seller_id=?",(uid,)) if current_user()["role"]=="seller" else product_rows()
    return render_template("seller.html",products=products)

@app.route("/seller/register",methods=["GET","POST"])
@login_required
def seller_register():
    if request.method=="POST":
        db().execute("UPDATE users SET role='seller' WHERE id=?",(current_user()["id"],)); db().commit()
        flash("Seller profile activated. You can now list products.","success"); return redirect(url_for("seller"))
    return render_template("seller_register.html")

@app.errorhandler(403)
def forbidden(_): return render_template("message.html",title="Access denied",message="You do not have permission to view this area."),403
@app.errorhandler(404)
def not_found(_): return render_template("message.html",title="Not found",message="That page or product could not be found."),404

init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)),debug=os.environ.get("NOVEX_DEBUG")=="1")
