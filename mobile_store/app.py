import os
from flask import Flask, render_template, request, session, redirect, url_for, flash
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from bson.objectid import ObjectId
from datetime import datetime

app = Flask(__name__)
# Using a fixed secret key so sessions don't expire every time the server restarts
app.secret_key = "nexgen_secret_key_123" 

# Attempt to connect to a real local MongoDB, fallback to mongomock if unavailable
try:
    from pymongo import MongoClient
    from pymongo.errors import ServerSelectionTimeoutError
    # 2 second timeout to quickly fallback
    client = MongoClient("mongodb://localhost:27017/", serverSelectionTimeoutMS=2000)
    client.server_info()  # Forces a call to check if server is available
    db = client.mobile_store
    print("Connected to actual MongoDB!")
except Exception as e:
    import mongomock
    client = mongomock.MongoClient()
    db = client.mobile_store
    print("Local MongoDB not found. Falling back to mongomock (Data will reset on restart).")

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if "user_id" not in session:
            flash("Please log in to access this page.")
            return redirect(url_for("login"))
        return f(*args, **kwargs)
    return decorated_function

# Seed the database if it's empty
def seed_database():
    if db.mobiles.count_documents({}) == 0:
        print("Seeding database with 4 mobile phones...")
        initial_mobiles = [
            {
                "name": "Nebula X Alpha",
                "brand": "Starnet",
                "price": 999.00,
                "description": "Experience the next frontier with a quantum display and hyper-speed processor.",
                "image_url": "https://images.unsplash.com/photo-1598327105666-5b89351cb31b?ixlib=rb-4.0.3&auto=format&fit=crop&w=800&q=80"
            },
            {
                "name": "Lumina Pro Max",
                "brand": "Aurora",
                "price": 1099.00,
                "description": "Capture the night perfectly. Advanced triple-lens system with AI enhancement.",
                "image_url": "https://images.unsplash.com/photo-1511707171634-5f897ff02aa9?ixlib=rb-4.0.3&auto=format&fit=crop&w=800&q=80"
            },
            {
                "name": "Echo Fold 3",
                "brand": "Nexus",
                "price": 1499.00,
                "description": "Unfold new possibilities. The ultimate multi-tasking powerhouse in your pocket.",
                "image_url": "https://images.unsplash.com/photo-1591337676887-a217a6970a8a?ixlib=rb-4.0.3&auto=format&fit=crop&w=800&q=80"
            },
            {
                "name": "Velocity Z1",
                "brand": "Horizon",
                "price": 799.00,
                "description": "Uncompromised gaming performance. 144Hz screen and dual cooling chambers.",
                "image_url": "https://images.unsplash.com/photo-1546054454-aa26e2b734c7?ixlib=rb-4.0.3&auto=format&fit=crop&w=800&q=80"
            }
        ]
        db.mobiles.insert_many(initial_mobiles)

seed_database()

@app.route("/")
def index():
    mobiles = list(db.mobiles.find())
    return render_template("index.html", mobiles=mobiles)

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        name = request.form.get("name")
        
        if db.users.find_one({"email": email}):
            flash("Email already exists. Please log in.")
            return redirect(url_for("login"))
            
        hashed_pw = generate_password_hash(password)
        db.users.insert_one({"name": name, "email": email, "password": hashed_pw})
        flash("Account created! Please log in.")
        return redirect(url_for("login"))
    return render_template("signup.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        user = db.users.find_one({"email": email})
        
        if user and check_password_hash(user["password"], password):
            session["user_id"] = str(user["_id"])
            session["username"] = user["name"]
            return redirect(url_for("index"))
        else:
            flash("Invalid email or password.")
            return redirect(url_for("login"))
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/book/<mobile_id>", methods=["GET", "POST"])
@login_required
def book(mobile_id):
    # Fix: Try finding by ObjectId, then fallback to string
    mobile = None
    try:
        mobile = db.mobiles.find_one({"_id": ObjectId(mobile_id)})
    except:
        pass
    
    if not mobile:
        mobile = db.mobiles.find_one({"_id": mobile_id})
        
    if not mobile:
        flash("Mobile phone not found.")
        return redirect(url_for("index"))
        
    if request.method == "POST":
        address = request.form.get("address")
        phone = request.form.get("phone")
        
        booking = {
            "user_id": session.get("user_id"),
            "mobile_id": str(mobile_id),
            "mobile_name": mobile.get("name"),
            "mobile_brand": mobile.get("brand"),
            "mobile_price": mobile.get("price"),
            "mobile_image": mobile.get("image_url"),
            "shipping_address": address,
            "contact_phone": phone,
            "booking_date": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        db.bookings.insert_one(booking)
        flash("Booking confirmed successfully!")
        return redirect(url_for("my_bookings"))
        
    return render_template("book.html", mobile=mobile)

@app.route("/my-bookings")
@login_required
def my_bookings():
    user_bookings = list(db.bookings.find({"user_id": session["user_id"]}))
    return render_template("my_bookings.html", bookings=user_bookings)

if __name__ == "__main__":
    # Note: Using port 5001 to avoid the macOS AirPlay conflict on port 5000
    app.run(debug=True, port=5001)