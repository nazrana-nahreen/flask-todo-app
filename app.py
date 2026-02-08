from flask import Flask, render_template, request, jsonify
from flask_sqlalchemy import SQLAlchemy
from dotenv import load_dotenv
import os
from google.genai import Client

# Load environment variables
load_dotenv()

# Flask app
app = Flask(__name__)

# Database config
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///db.sqlite"
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False

db = SQLAlchemy(app)

# Gemini API setup
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
if not GEMINI_API_KEY:
    raise RuntimeError("GEMINI_API_KEY is not set in .env file")

client = Client(api_key=GEMINI_API_KEY)


# ======================
# Database Model
# ======================
class Todo(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    title = db.Column(db.String(100), nullable=False)
    complete = db.Column(db.Boolean, default=False)

    def to_dict(self):
        return {
            "id": self.id,
            "title": self.title,
            "complete": self.complete
        }

# ======================
# Routes
# ======================
@app.route("/")
def home():
    return render_template("base.html")

# ======================
# REST API
# ======================
@app.route("/api/todos", methods=["GET"])
def get_todos():
    todos = Todo.query.all()
    return jsonify([todo.to_dict() for todo in todos]), 200


@app.route("/api/todos", methods=["POST"])
def create_todo():
    data = request.get_json()

    if not data or "title" not in data:
        return jsonify({"error": "Title is required"}), 400

    title = data["title"].strip()

    if not title:
        return jsonify({"error": "Title cannot be empty"}), 400

    if len(title) > 100:
        return jsonify({"error": "Title must be under 100 characters"}), 400

    todo = Todo(title=title)
    db.session.add(todo)
    db.session.commit()

    return jsonify(todo.to_dict()), 201


@app.route("/api/todos/<int:todo_id>", methods=["PATCH"])
def update_todo(todo_id):
    todo = Todo.query.get(todo_id)

    if not todo:
        return jsonify({"error": "Todo not found"}), 404

    data = request.get_json()

    if "complete" in data:
        todo.complete = data["complete"]

    if "title" in data:
        title = data["title"].strip()
        if not title:
            return jsonify({"error": "Title cannot be empty"}), 400
        todo.title = title

    db.session.commit()
    return jsonify(todo.to_dict()), 200


@app.route("/api/todos/<int:todo_id>", methods=["DELETE"])
def delete_todo(todo_id):
    todo = Todo.query.get(todo_id)

    if not todo:
        return jsonify({"error": "Todo not found"}), 404

    db.session.delete(todo)
    db.session.commit()

    return jsonify({"message": "Todo deleted"}), 200

# ======================
# AI Endpoint (Gemini)
# ======================
@app.route("/api/ai/suggest-task", methods=["POST"])
def suggest_task():
    try:
        data = request.get_json()

        if not data or "description" not in data:
            return jsonify({"error": "Description is required"}), 400

        user_input = data["description"].strip()

        if not user_input:
            return jsonify({"error": "Description cannot be empty"}), 400

        prompt = f"""
You are a task assistant.

User input:
{user_input}

Create ONE short, actionable to-do title.
Rules:
- Max 80 characters
- Start with a verb
- No quotes
- No explanations
"""

        response = client.models.generate_content(
            model="gemini-1.5-flash",
            contents=prompt
        )

        suggestion = response.text.strip()

        if len(suggestion) > 100:
            suggestion = suggestion[:97] + "..."

        return jsonify({
            "original": user_input,
            "suggestion": suggestion
        }), 200

    except Exception as e:
        print("AI Error:", e)
        return jsonify({"error": "AI generation failed"}), 500

# ======================
# Error Handlers
# ======================
@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Not found"}), 404


@app.errorhandler(500)
def internal_error(e):
    db.session.rollback()
    return jsonify({"error": "Internal server error"}), 500

# ======================
# Run App
# ======================
if __name__ == "__main__":
    with app.app_context():
        db.create_all()
    app.run(debug=True)
