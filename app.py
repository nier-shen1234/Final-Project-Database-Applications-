from flask import Flask, render_template, request, redirect, url_for, session
from werkzeug.security import generate_password_hash, check_password_hash
import sqlite3

app = Flask(__name__)
app.secret_key = "your_secret_key"  

def get_db_connection():
    conn = sqlite3.connect("RecipeSite_Database.db")
    conn.row_factory = sqlite3.Row
    return conn

@app.route("/")
def home():
    conn = get_db_connection()
    recipes = conn.execute("SELECT * FROM Recipe").fetchall()
    conn.close()
    return render_template("index.html", recipes=recipes)



@app.route("/recipe/<int:recipe_id>")
def recipe_detail(recipe_id):
    conn = get_db_connection()
    
    recipe = conn.execute("SELECT * FROM Recipe WHERE RecipeID = ?", (recipe_id,)).fetchone()
   
    ingredients = conn.execute("""
        SELECT i.IngredientName, ir.Quantity, ir.Unit 
        FROM Ingredients i
        JOIN Ingredients_Recipe ir ON i.IngredientID = ir.IngredientID
        WHERE ir.RecipeID = ?
    """, (recipe_id,)).fetchall()
    
    conn.close()
    return render_template("recipe_detail.html", recipe=recipe, ingredients=ingredients)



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


if __name__ == "__main__":
    app.run(debug=True)