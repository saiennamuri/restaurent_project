from flask import Flask, render_template, request, redirect, session
import mysql.connector
from config import DB_CONFIG
import qrcode
import os
from decimal import Decimal


app = Flask(__name__)
app.secret_key = "secret123"

db = mysql.connector.connect(**DB_CONFIG)
cursor = db.cursor(dictionary=True)

# ================= HOME =================
@app.route("/")
def home():
    return render_template("home.html")

# ================= CUSTOMER DETAILS =================
@app.route("/customer", methods=["GET", "POST"])
def customer():
    if request.method == "POST":
        name = request.form["name"]
        phone = request.form["phone"]

        cursor.execute("INSERT INTO customers (name, phone) VALUES (%s,%s)", (name, phone))
        db.commit()

        session["customer_id"] = cursor.lastrowid
        session["customer_name"] = name

        return redirect("/menu")

    return render_template("customer_details.html")

# ================= MENU =================


@app.route("/menu", methods=["GET", "POST"])
def menu():
    cursor.execute("SELECT * FROM items")
    items = cursor.fetchall()

    if request.method == "POST":
        total = Decimal('0.00')
        order_items = []

        for item in items:
            qty = request.form.get(f"quantity_{item['id']}")

            if qty and int(qty) > 0:
                qty = int(qty)
                price = item["price"]  # already Decimal
                subtotal = price * qty
                total += subtotal

                order_items.append((item["name"], price, qty, subtotal))

        gst = total * Decimal('0.05')
        grand_total = total + gst

        cursor.execute("""
            INSERT INTO orders (customer_id,total,gst,grand_total)
            VALUES (%s,%s,%s,%s)
        """, (session["customer_id"], total, gst, grand_total))
        db.commit()

        order_id = cursor.lastrowid

        for item in order_items:
            cursor.execute("""
                INSERT INTO order_items (order_id,item_name,price,quantity,subtotal)
                VALUES (%s,%s,%s,%s,%s)
            """, (order_id, item[0], item[1], item[2], item[3]))

        db.commit()

        session["grand_total"] = float(grand_total)
        session["order_id"] = order_id

        return redirect("/bill")

    return render_template("menu.html", items=items)

# ================= BILL =================
@app.route("/bill")
def bill():
    order_id = session.get("order_id")

    cursor.execute("""
        SELECT item_name, price, quantity, subtotal
        FROM order_items
        WHERE order_id = %s
    """, (order_id,))
    items = cursor.fetchall()

    cursor.execute("""
        SELECT total, gst, grand_total
        FROM orders
        WHERE id = %s
    """, (order_id,))
    totals = cursor.fetchone()

    return render_template("bill.html",
                           name=session["customer_name"],
                           items=items,
                           total=totals["total"],
                           gst=totals["gst"],
                           grand_total=totals["grand_total"])


# ================= QR PAYMENT =================
from decimal import Decimal
import qrcode

@app.route("/qr")
def qr():
    amount = session.get("grand_total")

    upi_id = "6303703475@ibl"   # 🔴 CHANGE THIS TO YOUR REAL UPI ID
    name = "DST Royal Dine"

    # Convert amount to 2 decimal format
    amount = Decimal(amount)
    formatted_amount = "{:.2f}".format(amount)

    upi_link = f"upi://pay?pa={upi_id}&pn={name}&am={formatted_amount}&cu=INR"

    img = qrcode.make(upi_link)
    path = "static/images/qr.png"
    img.save(path)

    return render_template("qr_payment.html", amount=formatted_amount)

@app.route("/payment_success")
def payment_success():
    order_id = session.get("order_id")

    cursor.execute("""
        UPDATE orders
        SET payment_status = 'Paid'
        WHERE id = %s
    """, (order_id,))
    db.commit()

    return redirect("/thankyou")


# ================= THANK YOU =================
@app.route("/thankyou")
def thankyou():
    return render_template("thankyou.html")

# ================= ADMIN LOGIN =================
@app.route("/admin", methods=["GET","POST"])
def admin():
    if request.method == "POST":
        username = request.form["username"]
        password = request.form["password"]

        cursor.execute("SELECT * FROM admin WHERE username=%s AND password=%s",
                       (username,password))
        admin = cursor.fetchone()

        if admin:
            return redirect("/dashboard")

    return render_template("admin_login.html")

# ================= DASHBOARD =================
@app.route("/dashboard")
def dashboard():
    cursor.execute("""
        SELECT customers.name,
               customers.phone,
               orders.total,
               orders.gst,
               orders.grand_total,
               orders.payment_status,
               orders.created_at
        FROM orders
        JOIN customers ON orders.customer_id = customers.id
        ORDER BY orders.created_at DESC
    """)
    data = cursor.fetchall()

    return render_template("dashboard.html", data=data)
@app.route('/feedback', methods=['GET', 'POST'])
def feedback():
    if request.method == 'POST':
        name = request.form['name']
        rating = request.form['rating']
        comments = request.form['comments']

        cursor.execute(
            "INSERT INTO feedback (customer_name, rating, comments) VALUES (%s, %s, %s)",
            (name, rating, comments)
        )
        db.commit()

        return redirect('/thankyou')

    return render_template('feedback.html')
if __name__ == "__main__":
    app.run(debug=True)
