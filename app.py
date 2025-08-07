from flask import Flask, render_template, request, send_file, redirect, url_for, Response, session, jsonify
import sqlite3
import csv
from io import StringIO
import datetime 
from functools import wraps
import psutil
import time

app = Flask(__name__)
app.secret_key = 'votre_cle_secrete_a_modifier'
DB_PATH = 'bande_passante.db'

# Authentification simple
USERNAME = 'admin'
PASSWORD = 'motdepasse'

# Variables globales pour stocker la dernière mesure
last_bytes_sent = psutil.net_io_counters().bytes_sent
last_bytes_recv = psutil.net_io_counters().bytes_recv
last_time = time.time()

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('logged_in'):
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated_function

@app.route('/login', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        if request.form['username'] == USERNAME and request.form['password'] == PASSWORD:
            session['logged_in'] = True
            return redirect(url_for('index'))
        else:
            error = 'Identifiants invalides.'
    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.pop('logged_in', None)
    return redirect(url_for('login'))

def get_historique(date_debut=None, date_fin=None):
    conn = sqlite3.connect('bande_passante.db')
    c = conn.cursor()
    if date_debut and date_fin:
        c.execute('SELECT * FROM historique WHERE jour BETWEEN ? AND ? ORDER BY jour ASC', (date_debut, date_fin))
    else:
        c.execute('SELECT * FROM historique ORDER BY jour DESC')
    results = c.fetchall()
    conn.close()
    return results

def convert_octets(val):
    if val is None:
        return "-"
    if val >= 1073741824:
        return f"{val/1073741824:.2f} Go"
    elif val >= 1048576:
        return f"{val/1048576:.2f} Mo"
    elif val >= 1024:
        return f"{val/1024:.2f} Ko"
    else:
        return f"{val} o"

def calcul_stats(results):
    # On ne prend que les valeurs non nulles
    valeurs = [row[3] for row in results if len(row) > 3 and row[3] is not None]
    if not valeurs:
        return {'total': 0, 'moyenne': 0, 'min': 0, 'max': 0}
    total = sum(valeurs)
    moyenne = total / len(valeurs)
    return {
        'total': total,
        'moyenne': moyenne,
        'min': min(valeurs),
        'max': max(valeurs)
    }

@app.route('/', methods=['GET', 'POST'])
@login_required
def index():
    results = []
    chart_labels = []
    chart_envoyes = []
    chart_recus = []
    chart_conso = []
    date_debut = date_fin = None
    if request.method == 'POST':
        date_debut = request.form.get('date_debut')
        date_fin = request.form.get('date_fin')
        results = get_historique(date_debut, date_fin)
    else:
        results = get_historique()
    # Conversion pour affichage et graphique
    display_results = []
    for row in results:
        conso_jour = row[3] if len(row) > 3 else 0
        display_results.append([
            row[0],
            convert_octets(row[1]),
            convert_octets(row[2]),
            convert_octets(conso_jour)
        ])
        chart_labels.append(row[0])
        chart_envoyes.append(round(row[1]/1048576, 2))
        chart_recus.append(round(row[2]/1048576, 2))
        chart_conso.append(round(conso_jour/1048576, 2) if conso_jour is not None else 0)
    stats = calcul_stats(results)
    stats_affiche = {k: convert_octets(v) for k, v in stats.items()}

    # Détection de pic de consommation
    alerte_pic = False
    if len(results) >= 8:
        # On prend les 7 jours précédents le dernier jour
        dernier_jour = results[0][0]
        conso_jour = results[0][3] if len(results[0]) > 3 else 0
        sept_derniers = [row[3] for row in results[1:8] if len(row) > 3 and row[3] is not None]
        if sept_derniers:
            moyenne_7 = sum(sept_derniers) / len(sept_derniers)
            if moyenne_7 > 0 and conso_jour > 2 * moyenne_7:
                alerte_pic = True

    return render_template('index.html', results=display_results, chart_labels=chart_labels, chart_envoyes=chart_envoyes, chart_recus=chart_recus, chart_conso=chart_conso, date_debut=date_debut, date_fin=date_fin, stats=stats_affiche, alerte_pic=alerte_pic)

@app.route('/export_csv')
@login_required
def export_csv():
    date_debut = request.args.get('date_debut')
    date_fin = request.args.get('date_fin')
    results = get_historique(date_debut, date_fin)
    si = StringIO()
    cw = csv.writer(si)
    cw.writerow(['Date', 'Octets envoyés', 'Octets reçus', 'Consommation du jour'])
    for row in results:
        conso_jour = row[3] if len(row) > 3 else 0
        cw.writerow([row[0], convert_octets(row[1]), convert_octets(row[2]), convert_octets(conso_jour)])
    output = si.getvalue()
    si.close()
    return Response(
        output,
        mimetype='text/csv',
        headers={'Content-Disposition': 'attachment;filename=historique_bande_passante.csv'}
    )

@app.route('/bande_passante')
def bande_passante():
    global last_bytes_sent, last_bytes_recv, last_time
    current = psutil.net_io_counters()
    now = time.time()
    elapsed = now - last_time
    if elapsed == 0:
        elapsed = 1  # éviter division par zéro
    sent_per_sec = (current.bytes_sent - last_bytes_sent) / elapsed / 1024
    recv_per_sec = (current.bytes_recv - last_bytes_recv) / elapsed / 1024
    last_bytes_sent = current.bytes_sent
    last_bytes_recv = current.bytes_recv
    last_time = now
    return jsonify({
        'upload_kbps': round(sent_per_sec, 2),
        'download_kbps': round(recv_per_sec, 2)
    })

@app.route('/conso_jour')
def conso_jour():
    import psutil
    import datetime
    import sqlite3
    # Date du jour
    aujourdhui = datetime.date.today().isoformat()
    # Connexion à la base
    conn = sqlite3.connect('bande_passante.db')
    c = conn.cursor()
    c.execute('SELECT envoyes, recus FROM historique WHERE jour = ?', (aujourdhui,))
    row = c.fetchone()
    conn.close()
    if not row:
        return {'conso_jour': 0}
    envoyes_minuit, recus_minuit = row
    net = psutil.net_io_counters()
    envoyes_now = net.bytes_sent
    recus_now = net.bytes_recv
    conso = max(0, (envoyes_now - envoyes_minuit) + (recus_now - recus_minuit))
    return {'conso_jour': conso}


def collect_daily_bandwidth():
    conn = sqlite3.connect(DB_PATH)
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS historique (
        jour TEXT PRIMARY KEY,
        envoyes INTEGER,
        recus INTEGER,
        conso_jour INTEGER
    )''')
    conn.commit()

    # Date du jour
    aujourdhui = datetime.date.today().isoformat()

    # Récupération des données réseau actuelles
    net = psutil.net_io_counters()
    envoyes = net.bytes_sent
    recus = net.bytes_recv

    # Récupération de la dernière entrée dans la base
    c.execute('SELECT jour, envoyes, recus, conso_jour FROM historique ORDER BY jour DESC LIMIT 1')
    der = c.fetchone()

    if der:
        _, der_envoyes, der_recus, _ = der
        increment = (envoyes - der_envoyes) + (recus - der_recus)
        if increment < 0:
            increment = 0
    else:
        increment = 0

    # Vérifier si une entrée existe déjà pour aujourd'hui
    c.execute('SELECT envoyes, recus, conso_jour FROM historique WHERE jour = ?', (aujourdhui,))
    existant = c.fetchone()

    if existant:
        nouveau_conso = existant[2] + increment
        c.execute('''UPDATE historique 
                     SET envoyes = ?, recus = ?, conso_jour = ? 
                     WHERE jour = ?''',
                  (envoyes, recus, nouveau_conso, aujourdhui))
    else:
        c.execute('INSERT INTO historique (jour, envoyes, recus, conso_jour) VALUES (?, ?, ?, ?)',
                  (aujourdhui, envoyes, recus, increment))

    conn.commit()
    conn.close()
    return increment
@app.route('/CollectDaily')
def collect_daily():
    increment = collect_daily_bandwidth()
    return jsonify({"status": "ok", "increment": increment})

if __name__ == '__main__':
    app.run(debug=True)
