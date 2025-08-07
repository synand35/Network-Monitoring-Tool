import sqlite3
import psutil
import datetime
import os

DB_PATH = 'bande_passante.db'

# Crée la table si elle n'existe pas
conn = sqlite3.connect(DB_PATH)
c = conn.cursor()
c.execute('''CREATE TABLE IF NOT EXISTS historique (
    jour TEXT PRIMARY KEY,
    envoyes INTEGER,
    recus INTEGER,
    conso_jour INTEGER
)''')
conn.commit()

# Récupère la date du jour
aujourdhui = datetime.date.today().isoformat()

# Récupère les compteurs réseau
net = psutil.net_io_counters()

envoyes = net.bytes_sent
recus = net.bytes_recv

# Cherche la dernière entrée
c.execute('SELECT envoyes, recus FROM historique ORDER BY jour DESC LIMIT 1')
der = c.fetchone()
if der:
    conso_jour = (envoyes - der[0]) + (recus - der[1])
    if conso_jour < 0:
        conso_jour = 0  # Protection overflow/reset
else:
    conso_jour = 0

# Insère la nouvelle entrée
c.execute('INSERT OR REPLACE INTO historique (jour, envoyes, recus, conso_jour) VALUES (?, ?, ?, ?)',
          (aujourdhui, envoyes, recus, conso_jour))
conn.commit()
conn.close()

print(f"Bande passante du {aujourdhui} enregistrée : envoyés={envoyes}, reçus={recus}, consommation du jour={conso_jour} octets") 