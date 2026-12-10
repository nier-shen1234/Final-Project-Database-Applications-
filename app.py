from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3
from datetime import datetime

app = Flask(__name__)
app.secret_key = "your_secret_key"  


def get_db_connection():
    conn = sqlite3.connect("RecipeSite_Database.db")
    conn.row_factory = sqlite3.Row
    return conn

def init_favorites_table():
    conn = get_db_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS Favorite (
            FavoriteID INTEGER PRIMARY KEY,
            UserID INTEGER NOT NULL,
            RecipeID INTEGER NOT NULL,
            UNIQUE(UserID, RecipeID)
        )
    """)
    conn.commit()
    conn.close()
init_favorites_table()

@app.route("/")
def home():
    conn = get_db_connection()
    selected_category = request.args.get("category")
    categories = conn.execute("SELECT * FROM Category").fetchall()
    
    if selected_category:
        recipes = conn.execute("""
            SELECT r.* FROM Recipe r
            JOIN Recipe_Category rc ON r.RecipeID = rc.RecipeID
            WHERE rc.CategoryID = ?
        """, (selected_category,)).fetchall()
    else:
        recipes = conn.execute("SELECT * FROM Recipe").fetchall()

    conn.close()
    return render_template("index.html", recipes=recipes, categories=categories, selected_category=selected_category)



@app.route("/recipe/<int:recipe_id>", methods=["GET", "POST"])
def recipe_detail(recipe_id):
    conn = get_db_connection()
    
    # Handle review submission
    if request.method == "POST":
        if "user_id" not in session:
            conn.close()
            return redirect(url_for("login"))
            
        star_rating = request.form["rating"]
        user_id = session["user_id"]
        review_date = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        
        existing = conn.execute(
            "SELECT ReviewID FROM Review WHERE RecipeID = ? AND UserID = ?",
            (recipe_id, user_id),
        ).fetchone()

        if existing:
            conn.execute(
                "UPDATE Review SET StarRating = ?, ReviewDate = ? WHERE ReviewID = ?",
                (star_rating, review_date, existing["ReviewID"]),
            )
        else:
            max_id = conn.execute("SELECT MAX(ReviewID) FROM Review").fetchone()[0]
            next_review_id = 1 if max_id is None else max_id + 1

            conn.execute(
                "INSERT INTO Review (ReviewID, RecipeID, UserID, StarRating, ReviewDate) VALUES (?, ?, ?, ?, ?)",
                (next_review_id, recipe_id, user_id, star_rating, review_date),
            )
        conn.commit()
        conn.close()
        return redirect(url_for("recipe_detail", recipe_id=recipe_id))

    recipe = conn.execute("SELECT * FROM Recipe WHERE RecipeID = ?", (recipe_id,)).fetchone()
    
    ingredients = conn.execute("""
        SELECT i.IngredientName, ir.Quantity, ir.Unit 
        FROM Ingredients i
        JOIN Ingredients_Recipe ir ON i.IngredientID = ir.IngredientID
        WHERE ir.RecipeID = ?
    """, (recipe_id,)).fetchall()
    
    reviews = conn.execute("""
        SELECT r.StarRating, r.ReviewDate, u.Username
        FROM Review r
        JOIN User u ON r.UserID = u.UserID
        WHERE r.RecipeID = ?
    """, (recipe_id,)).fetchall()

    # Check if this recipe is in the user's favorites
    is_favorite = False
    if "user_id" in session:
        fav = conn.execute(
            "SELECT 1 FROM Favorite WHERE UserID = ? AND RecipeID = ?",
            (session["user_id"], recipe_id)
        ).fetchone()
        is_favorite = fav is not None
    
    conn.close()
    return render_template(
        "recipe_detail.html", 
        recipe=recipe, 
        ingredients=ingredients, 
        reviews=reviews, 
        is_favorite=is_favorite
    )


@app.route("/toggle_favorite/<int:recipe_id>", methods=["POST"])
def toggle_favorite(recipe_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
        
    user_id = session["user_id"]
    conn = get_db_connection()
    
    existing = conn.execute(
        "SELECT FavoriteID FROM Favorite WHERE UserID = ? AND RecipeID = ?",
        (user_id, recipe_id)
    ).fetchone()
    
    if existing:
        conn.execute("DELETE FROM Favorite WHERE FavoriteID = ?", (existing["FavoriteID"],))
    else:
        max_id = conn.execute("SELECT MAX(FavoriteID) FROM Favorite").fetchone()[0]
        next_id = 1 if max_id is None else max_id + 1
        conn.execute(
            "INSERT INTO Favorite (FavoriteID, UserID, RecipeID) VALUES (?, ?, ?)",
            (next_id, user_id, recipe_id)
        )
        
    conn.commit()
    conn.close()
    return redirect(url_for("recipe_detail", recipe_id=recipe_id))


@app.route("/favorites")
def favorites():
    if "user_id" not in session:
        return redirect(url_for("login"))
        
    conn = get_db_connection()
    fav_recipes = conn.execute("""
        SELECT r.* FROM Recipe r
        JOIN Favorite f ON r.RecipeID = f.RecipeID
        WHERE f.UserID = ?
    """, (session["user_id"],)).fetchall()
    conn.close()
    
    return render_template("favorites.html", recipes=fav_recipes)


@app.route("/register", methods=["GET", "POST"])
def register():
    error = None
    if request.method == "POST":
        username = request.form["username"]
        email = request.form["email"]
        password = request.form["password"]
        
        hashed_password = generate_password_hash(password)
        
        conn = get_db_connection()
        try:
            # 1. Find the current maximum UserID and increment it by 1
            max_id = conn.execute("SELECT MAX(UserID) FROM User").fetchone()[0]
            next_id = 1 if max_id is None else max_id + 1
            
            # 2. Insert the user including the new explicit UserID
            conn.execute(
                "INSERT INTO User (UserID, Username, Email, PasswordHash) VALUES (?, ?, ?, ?)",
                (next_id, username, email, hashed_password)
            )
            conn.commit()
            conn.close()
            return redirect(url_for("login"))
        except sqlite3.IntegrityError:
            conn.close()
            error = "Username or email already exists!"
        
    return render_template("register.html", error=error)



@app.route("/login", methods=["GET", "POST"])
def login():
    error = None
    if request.method == "POST":
        login_input = request.form["username"]  
        password = request.form["password"]
        
        conn = get_db_connection()
        user = conn.execute(
            "SELECT * FROM User WHERE Username = ? OR Email = ?", 
            (login_input, login_input)
        ).fetchone()
        conn.close()
        
        if user and check_password_hash(user["PasswordHash"], password):
            session["user_id"] = user["UserID"]
            session["username"] = user["Username"]
            return redirect(url_for("home"))
        else:
            error = "Invalid username/email or password!"
            
    return render_template("login.html", error=error)


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))



@app.route("/add_recipe", methods=["GET", "POST"])
def add_recipe():
    if "user_id" not in session:
        return redirect(url_for("login"))

    conn = get_db_connection()
    categories = conn.execute("SELECT * FROM Category").fetchall()

    if request.method == "POST":
        title = request.form["title"]
        description = request.form["description"]
        servings = request.form["servings"]
        cook_time = request.form["cook_time"]
        category_id = request.form.get("category_id")
        user_id = session["user_id"]
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")

        max_id = conn.execute("SELECT MAX(RecipeID) FROM Recipe").fetchone()[0]
        next_recipe_id = 1 if max_id is None else max_id + 1

        conn.execute(
            """INSERT INTO Recipe (RecipeID, Title, Description, UserID, CreationDate, UpdateDate, Servings, CookTime)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (next_recipe_id, title, description, user_id, now, now, servings, cook_time),
        )

        if category_id:
            conn.execute(
                "INSERT INTO Recipe_Category (RecipeID, CategoryID) VALUES (?, ?)",
                (next_recipe_id, category_id),
            )

        conn.commit()
        conn.close()
        return redirect(url_for("recipe_detail", recipe_id=next_recipe_id))

    conn.close()
    return render_template("add_recipe.html", categories=categories)


if __name__ == "__main__":
    app.run(debug=True)