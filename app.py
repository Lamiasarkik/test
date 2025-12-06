from flask import Flask, render_template, redirect, url_for, request, session, flash
from flask_sqlalchemy import SQLAlchemy
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime
import os

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret-key-change-in-production")
app.config['SQLALCHEMY_DATABASE_URI'] = os.environ.get(
    "DATABASE_URL", 
    "mysql+pymysql://root:root@127.0.0.1/nostimo"
)
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

db = SQLAlchemy(app)

# ==================== MODELS ====================

class User(db.Model):
    __tablename__ = 'users'
    id = db.Column(db.Integer, primary_key=True)
    email = db.Column(db.String(255), unique=True, nullable=False)
    password_hash = db.Column(db.String(255), nullable=False)
    name = db.Column(db.String(100))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    favorites = db.relationship('Favorite', backref='user', lazy=True, cascade='all, delete-orphan')

class Recipe(db.Model):
    __tablename__ = 'recipes'
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(255), nullable=False)
    category = db.Column(db.String(50), nullable=False)
    description = db.Column(db.Text)
    image_url = db.Column(db.String(255))
    prep_time = db.Column(db.Integer)
    cook_time = db.Column(db.Integer)
    servings = db.Column(db.Integer)
    ingredients = db.Column(db.Text)
    instructions = db.Column(db.Text)
    created_by = db.Column(db.Integer, db.ForeignKey('users.id'))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    favorites = db.relationship('Favorite', backref='recipe', lazy=True, cascade='all, delete-orphan')

class Favorite(db.Model):
    __tablename__ = 'favorites'
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False)
    recipe_id = db.Column(db.Integer, db.ForeignKey('recipes.id'), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

# ==================== ROUTES ====================

@app.route("/")
def index():
    user = None
    if "user_id" in session:
        user = User.query.get(session["user_id"])
    
    recipes = Recipe.query.all()
    return render_template("index.html", user=user, recipes=recipes)

@app.route("/menu")
def menu():
    brownies = Recipe.query.filter_by(category="brownie").limit(3).all()
    cookies = Recipe.query.filter_by(category="cookie").limit(3).all()
    items = brownies + cookies
    
    user = None
    if "user_id" in session:
        user = User.query.get(session["user_id"])
    
    return render_template("menu.html", items=items, user=user)

@app.route("/recipe/<int:rid>")
def recipe_detail(rid):
    recipe = Recipe.query.get_or_404(rid)
    user = None
    is_favorite = False
    
    if "user_id" in session:
        user = User.query.get(session["user_id"])
        is_favorite = Favorite.query.filter_by(
            user_id=user.id, 
            recipe_id=rid
        ).first() is not None
    
    return render_template("recipe_detail.html", recipe=recipe, user=user, is_favorite=is_favorite)

@app.route("/auth/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        email = request.form.get("email")
        name = request.form.get("name")
        password = request.form.get("password")
        
        if not email or not password:
            flash("Email and password are required", "error")
            return render_template("signup.html")
        
        if User.query.filter_by(email=email).first():
            flash("Email already registered", "error")
            return render_template("signup.html")
        
        user = User(
            email=email,
            name=name,
            password_hash=generate_password_hash(password)
        )
        db.session.add(user)
        db.session.commit()
        
        session["user_id"] = user.id
        flash("Account created successfully!", "success")
        return redirect(url_for("index"))
    
    return render_template("signup.html")

@app.route("/auth/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email")
        password = request.form.get("password")
        
        user = User.query.filter_by(email=email).first()
        
        if user and check_password_hash(user.password_hash, password):
            session["user_id"] = user.id
            flash("Logged in successfully!", "success")
            return redirect(url_for("index"))
        
        flash("Invalid email or password", "error")
    
    return render_template("login.html")

@app.route("/auth/logout")
def logout():
    session.pop("user_id", None)
    flash("Logged out successfully", "success")
    return redirect(url_for("index"))

@app.route("/profile")
def profile():
    if "user_id" not in session:
        flash("Please login to view your profile", "error")
        return redirect(url_for("login"))
    
    user = User.query.get(session["user_id"])
    favorites = Favorite.query.filter_by(user_id=user.id).all()
    favorite_recipes = [fav.recipe for fav in favorites]
    
    return render_template("profile.html", user=user, favorites=favorite_recipes)

@app.route("/favorites/toggle/<int:recipe_id>", methods=["POST"])
def toggle_favorite(recipe_id):
    if "user_id" not in session:
        flash("Please login to save favorites", "error")
        return redirect(url_for("login"))
    
    user_id = session["user_id"]
    favorite = Favorite.query.filter_by(user_id=user_id, recipe_id=recipe_id).first()
    
    if favorite:
        db.session.delete(favorite)
        db.session.commit()
        flash("Removed from favorites", "success")
    else:
        new_favorite = Favorite(user_id=user_id, recipe_id=recipe_id)
        db.session.add(new_favorite)
        db.session.commit()
        flash("Added to favorites", "success")
    
    return redirect(url_for("recipe_detail", rid=recipe_id))

# ==================== DATABASE INITIALIZATION ====================

def init_db():
    """Initialize database with tables and seed data"""
    with app.app_context():
        db.create_all()
        
        # Check if data already exists
        if Recipe.query.first():
            print("Database already initialized")
            return
        
        # Create seed recipes
        recipes_data = [
            # BROWNIES
            {
                "name": "Classic Fudge Brownies",
                "category": "brownie",
                "description": "Rich, dense chocolate brownies with a fudgy center",
                "image_url": "https://images.unsplash.com/photo-1607920591413-4ec007e70023?w=400",
                "prep_time": 15,
                "cook_time": 30,
                "servings": 16,
                "ingredients": "1 cup butter\n2 cups sugar\n4 eggs\n3/4 cup cocoa powder\n1 cup flour\n1/2 tsp salt\n1/2 tsp baking powder\n1 tsp vanilla extract",
                "instructions": "1. Preheat oven to 350°F (175°C)\n2. Melt butter and mix with sugar\n3. Add eggs one at a time\n4. Mix in cocoa, flour, salt, and baking powder\n5. Pour into greased 9x13 pan\n6. Bake for 25-30 minutes\n7. Cool before cutting"
            },
            {
                "name": "Salted Caramel Brownies",
                "category": "brownie",
                "description": "Decadent brownies swirled with salted caramel sauce",
                "image_url": "https://images.unsplash.com/photo-1564355808539-22fda35bed7e?w=400",
                "prep_time": 20,
                "cook_time": 35,
                "servings": 12,
                "ingredients": "1 cup butter\n2 cups sugar\n4 eggs\n3/4 cup cocoa powder\n1 cup flour\n1/2 cup caramel sauce\n1 tsp sea salt\n1 tsp vanilla",
                "instructions": "1. Preheat oven to 350°F\n2. Make brownie batter as usual\n3. Pour half into pan\n4. Drizzle caramel and swirl\n5. Add remaining batter\n6. Top with more caramel swirls\n7. Sprinkle sea salt\n8. Bake 30-35 minutes"
            },
            {
                "name": "Triple Chocolate Brownies",
                "category": "brownie",
                "description": "Ultimate chocolate lover's dream with three types of chocolate",
                "image_url": "https://images.unsplash.com/photo-1590080876359-5c5e08ac6c5e?w=400",
                "prep_time": 20,
                "cook_time": 30,
                "servings": 16,
                "ingredients": "1 cup butter\n2 cups sugar\n4 eggs\n3/4 cup cocoa powder\n1 cup flour\n1 cup dark chocolate chips\n1 cup milk chocolate chips\n1/2 cup white chocolate chips",
                "instructions": "1. Preheat oven to 350°F\n2. Prepare brownie batter\n3. Fold in all chocolate chips\n4. Pour into prepared pan\n5. Bake 28-30 minutes\n6. Cool completely before cutting"
            },
            # COOKIES
            {
                "name": "Chocolate Chip Cookies",
                "category": "cookie",
                "description": "Classic homemade chocolate chip cookies, crispy edges with soft centers",
                "image_url": "https://images.unsplash.com/photo-1499636136210-6f4ee915583e?w=400",
                "prep_time": 15,
                "cook_time": 12,
                "servings": 24,
                "ingredients": "2 1/4 cups flour\n1 tsp baking soda\n1 tsp salt\n1 cup butter\n3/4 cup sugar\n3/4 cup brown sugar\n2 eggs\n2 tsp vanilla\n2 cups chocolate chips",
                "instructions": "1. Preheat oven to 375°F\n2. Mix flour, baking soda, salt\n3. Cream butter and sugars\n4. Add eggs and vanilla\n5. Gradually mix in flour mixture\n6. Fold in chocolate chips\n7. Drop spoonfuls on baking sheet\n8. Bake 10-12 minutes"
            },
            {
                "name": "Oatmeal Raisin Cookies",
                "category": "cookie",
                "description": "Chewy oatmeal cookies packed with plump raisins and warm spices",
                "image_url": "https://images.unsplash.com/photo-1590080876351-be933ae00138?w=400",
                "prep_time": 15,
                "cook_time": 12,
                "servings": 30,
                "ingredients": "1 cup butter\n1 cup brown sugar\n1/2 cup sugar\n2 eggs\n1 tsp vanilla\n1 1/2 cups flour\n1 tsp cinnamon\n3 cups oats\n1 cup raisins",
                "instructions": "1. Preheat oven to 350°F\n2. Cream butter and sugars\n3. Add eggs and vanilla\n4. Mix flour and cinnamon\n5. Stir in oats and raisins\n6. Drop on baking sheets\n7. Bake 10-12 minutes"
            },
            {
                "name": "Double Chocolate Cookies",
                "category": "cookie",
                "description": "Rich chocolate cookies loaded with chocolate chunks",
                "image_url": "https://images.unsplash.com/photo-1558961363-fa8fdf82db35?w=400",
                "prep_time": 20,
                "cook_time": 11,
                "servings": 24,
                "ingredients": "1 cup butter\n1 1/2 cups sugar\n2 eggs\n2 tsp vanilla\n2 cups flour\n3/4 cup cocoa powder\n1 tsp baking soda\n1/2 tsp salt\n2 cups chocolate chunks",
                "instructions": "1. Preheat oven to 350°F\n2. Cream butter and sugar\n3. Add eggs and vanilla\n4. Mix dry ingredients\n5. Combine wet and dry\n6. Fold in chocolate chunks\n7. Scoop onto baking sheets\n8. Bake 10-11 minutes"
            }
        ]
        
        for recipe_data in recipes_data:
            recipe = Recipe(**recipe_data)
            db.session.add(recipe)
        
        db.session.commit()
        print("Database initialized with seed data!")

if __name__ == "__main__":
    init_db()
    app.run(debug=True, host="0.0.0.0", port=5000)