import psutil
import sqlite3
from datetime import date, timedelta

def init_db():
    conn = sqlite3.connect('bande_passante.db')
    c = conn.cursor()
    # Ajout de la colonne consommation_jour si elle n'existe pas
    c.execute('''
        CREATE TABLE IF NOT EXISTS historique (
            jour TEXT PRIMARY KEY,
            octets_envoyes INTEGER,
            octets_recus INTEGER,
            consommation_jour INTEGER
        )
    ''')
    # Migration si la colonne n'existe pas (pour anciens utilisateurs)
    c.execute("PRAGMA table_info(historique)")
    columns = [col[1] for col in c.fetchall()]
    if 'consommation_jour' not in columns:
        try:
            c.execute('ALTER TABLE historique ADD COLUMN consommation_jour INTEGER')
        except sqlite3.OperationalError:
            pass  # Colonne déjà existante
    # Mettre à jour les anciennes lignes avec 0 si NULL
    c.execute('UPDATE historique SET consommation_jour = 0 WHERE consommation_jour IS NULL')
    conn.commit()
    conn.close()

def enregistrer_mesure():
    counters = psutil.net_io_counters()
    envoyes = counters.bytes_sent
    recus = counters.bytes_recv
    aujourdhui = date.today().isoformat()
    hier = (date.today() - timedelta(days=1)).isoformat()

    conn = sqlite3.connect('bande_passante.db')
    c = conn.cursor()
    # Récupérer la valeur de la veille
    c.execute('SELECT octets_envoyes FROM historique WHERE jour=?', (hier,))
    row = c.fetchone()
    if row:
        consommation_jour = envoyes - row[0]
        if consommation_jour < 0:
            consommation_jour = envoyes  # Cas de redémarrage
    else:
        consommation_jour = envoyes  # Premier jour ou pas de donnée veille

    c.execute('SELECT * FROM historique WHERE jour=?', (aujourdhui,))
    row_today = c.fetchone()
    if row_today:
        c.execute('''
            UPDATE historique
            SET octets_envoyes=?, octets_recus=?, consommation_jour=?
            WHERE jour=?
        ''', (envoyes, recus, consommation_jour, aujourdhui))
    else:
        c.execute('''
            INSERT INTO historique (jour, octets_envoyes, octets_recus, consommation_jour)
            VALUES (?, ?, ?, ?)
        ''', (aujourdhui, envoyes, recus, consommation_jour))
    conn.commit()
    conn.close()

if __name__ == "__main__":
    init_db()
    enregistrer_mesure() 