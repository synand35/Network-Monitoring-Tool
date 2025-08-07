from flask import Flask, request, jsonify
import sqlite3
import os
from datetime import datetime
    
app = Flask(__name__)
DB_PATH = "data/bande_passante.db"

# Créer la base si elle n'existe pas
def init_db():
    os.makedirs("data", exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS usage (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            machine TEXT,
            bytes_sent INTEGER,
            bytes_recv INTEGER,
            timestamp TEXT
        )
    ''')
    conn.commit()
    conn.close()

@app.route("/")
def home():
    return "Serveur de bande passante en ligne."

@app.route("/api/usage", methods=["POST"])
def recevoir_donnees():
    data = request.json
    machine = data.get("machine")
    sent = data.get("bytes_sent")
    recv = data.get("bytes_recv")
    timestamp = datetime.now().isoformat()

    if not all([machine, sent, recv]):
        return jsonify({"error": "Données incomplètes"}), 400

    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO usage (machine, bytes_sent, bytes_recv, timestamp) VALUES (?, ?, ?, ?)",
                   (machine, sent, recv, timestamp))
    conn.commit()
    conn.close()

    return jsonify({"status": "OK", "timestamp": timestamp})

@app.route("/api/history", methods=["GET"])
def afficher_historique():
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    cursor.execute("SELECT * FROM usage ORDER BY timestamp DESC LIMIT 100")
    rows = cursor.fetchall()
    conn.close()

    data = []
    for row in rows:
        data.append({
            "id": row[0],
            "machine": row[1],
            "bytes_sent": row[2],
            "bytes_recv": row[3],
            "timestamp": row[4]
        })

    return jsonify(data)

if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", port=8000)
