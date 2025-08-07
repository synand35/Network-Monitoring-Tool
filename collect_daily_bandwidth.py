import sqlite3
import psutil
import datetime

DB_PATH = 'bande_passante.db'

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

# Récupération de la dernière entrée dans la base de données (toutes dates confondues)
c.execute('SELECT jour, envoyes, recus, conso_jour FROM historique ORDER BY jour DESC LIMIT 1')
der = c.fetchone()

# Calcul de la consommation du jour depuis la dernière exécution
if der:
    dernier_jour, der_envoyes, der_recus, ancienne_conso = der
    increment = (envoyes - der_envoyes) + (recus - der_recus)
    if increment < 0:
        increment = 0
else:
    increment = 0

# Vérifier si une entrée existe déjà pour aujourd'hui
c.execute('SELECT envoyes, recus, conso_jour FROM historique WHERE jour = ?', (aujourdhui,))
existant = c.fetchone()

if existant:
    # Mise à jour cumulative
    nouveau_conso = existant[2] + increment
    c.execute('''UPDATE historique 
                 SET envoyes = ?, recus = ?, conso_jour = ? 
                 WHERE jour = ?''',
              (envoyes, recus, nouveau_conso, aujourdhui))
else:
    # Insertion première fois du jour
    c.execute('INSERT INTO historique (jour, envoyes, recus, conso_jour) VALUES (?, ?, ?, ?)',
              (aujourdhui, envoyes, recus, increment))

conn.commit()
conn.close()
