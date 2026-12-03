
import sys
sys.path.insert(0, './recommender_system')

from flask import Flask, request, jsonify
from flask_cors import CORS
import mysql.connector
import pyodbc

from data.data_loader import load_data
from preprocessing.text_cleaner import clean_text
from models.similarity_model import SimilarityModel
from recommender.recommender_engine import Recommender

app = Flask(__name__)
CORS(app)

# ══════════════════════════════════════
#  ⚙️ CONFIG — MODIFIE ICI
# ══════════════════════════════════════

SQL_SERVER_HOST     = "ASUS-X515EP"           
SQL_SERVER_DB       = "thunder"          
SQL_SERVER_USER     = "talend_user"          
SQL_SERVER_PASSWORD = "Talend123!"      

# ══════════════════════════════════════
#  CONNEXION MySQL — Login + IA
# ══════════════════════════════════════

def get_db():
    return mysql.connector.connect(
        host="localhost",
        user="root",
        password="",
        database="thunder"
    )

# ══════════════════════════════════════
#  CONNEXION SQL Server — Dashboard
# ══════════════════════════════════════

# ✅ CORRECT — utilise les variables
def get_dwh():
    conn = pyodbc.connect(
        f'DRIVER={{SQL Server}};'
        f'SERVER={SQL_SERVER_HOST};'      # ← variable
        f'DATABASE={SQL_SERVER_DB};'      # ← variable
        f'UID={SQL_SERVER_USER};'         # ← variable
        f'PWD={SQL_SERVER_PASSWORD};'     # ← variable
        f'TrustServerCertificate=yes;'
    )
    return conn

def dwh_query(sql, params=()):
    conn = get_dwh()
    cursor = conn.cursor()
    cursor.execute(sql, params)
    columns = [col[0] for col in cursor.description]
    rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
    conn.close()
    return rows

def dwh_one(sql, params=()):
    results = dwh_query(sql, params)
    return results[0] if results else {}

# ══════════════════════════════════════
#  CHARGEMENT MODÈLE IA AU DÉMARRAGE
# ══════════════════════════════════════

print("\n" + "="*50)
print("  THUNDER EXPRESS — Chargement modèle IA")
print("="*50)

try:
    print("\n[1/4] Chargement des données depuis MySQL...")
    df = load_data()
    print(f"       {len(df)} lignes chargées")

    print("[2/4] Nettoyage du texte...")
    df = clean_text(df)
    print("       Nettoyage terminé")

    print("[3/4] Préparation des produits...")
    product_df = (
        df.groupby('product_name', as_index=False)
        .agg({
            'product_id':  'first',
            'supplier_id': 'first',
            'path':        'first',
            'price':       'first'
        })
    )
    product_df['text'] = (
        product_df['product_name'] + " supplier_" +
        product_df['supplier_id'].astype(str)
    )
    print(f"       {len(product_df)} produits préparés")



    print("[4/4] Entraînement TF-IDF + Cosine Similarity...")
    model       = SimilarityModel()
    model.fit(product_df['text'])
    cosine_sim  = model.get_similarity_matrix()
    recommender = Recommender(df, product_df, cosine_sim)
    print("      Modèle prêt !")

    IA_READY = True
    print("\n Modèle IA chargé avec succès !")
    print("="*50 + "\n")

except Exception as e:
    IA_READY    = False
    recommender = None
    print(f"\n❌ Erreur chargement modèle : {e}")
    print("="*50 + "\n")

# ══════════════════════════════════════
#  ROUTE — LOGIN (MySQL)
# ══════════════════════════════════════

@app.route('/auth/login', methods=['POST'])
def login():
    data     = request.json
    email    = data.get('email')
    password = data.get('password')

    try:
        db     = get_db()
        cursor = db.cursor(dictionary=True)
        cursor.execute("""
            SELECT id, nom, email, role, id_client
            FROM foodai_users
            WHERE email = %s AND password = %s
        """, (email, password))
        user = cursor.fetchone()
        cursor.close()
        db.close()

        if not user:
            return jsonify({"error": "Identifiants incorrects"}), 401

        print(f"✅ Connecté: {user['nom']} ({user['role']})")
        return jsonify({
            "id":          user['id'],
            "nom":         user['nom'],
            "email":       user['email'],
            "role":        user['role'],
            "id_client":   user['id_client'],
            "token":       f"token-{user['role']}-{user['id']}",
            "preferences": []
        })

    except Exception as e:
        return jsonify({"error": str(e)}), 500
    


@app.route('/auth/register', methods=['POST'])
def register():
    data      = request.json
    nom       = data.get('nom')
    email     = data.get('email')
    password  = data.get('password')
    telephone = data.get('telephone', '')

    try:
        db     = get_db()
        cursor = db.cursor(dictionary=True)

        # Vérifier si email existe déjà
        cursor.execute("SELECT id FROM foodai_users WHERE email = %s", (email,))
        existing = cursor.fetchone()
        if existing:
            cursor.close()
            db.close()
            return jsonify({"error": "Cet email est déjà utilisé."}), 409
 # Générer un id_client unique
        cursor.execute("SELECT COALESCE(MAX(id_client), 0) + 1 as next_id FROM foodai_users")
        next_id_client = cursor.fetchone()['next_id']

        # Insérer avec id_client auto-généré
        cursor.execute("""
            INSERT INTO foodai_users (nom, email, password, role, telephone, id_client)
            VALUES (%s, %s, %s, 'client', %s, %s)
        """, (nom, email, password, telephone, next_id_client))
        db.commit()

        new_id = cursor.lastrowid
        cursor.close()
        db.close()

        print(f"✅ Nouveau compte: {nom} ({email}) — id_client: {next_id_client}")
        return jsonify({
            "message":   "Compte créé avec succès",
            "id":        new_id,
            "id_client": next_id_client,
            "nom":       nom,
            "email":     email,
            "role":      "client"
        }), 201

    except Exception as e:
        print(f"❌ Erreur register: {e}")

        return jsonify({"error": str(e)}), 500
@app.route('/api/client/commandes/<int:id_client>', methods=['GET'])
def client_commandes(id_client):
    try:
        conn = get_dwh()
        cursor = conn.cursor()
        cursor.execute("""
        select
        f.ID_COMMAND,
        f.DateKey,
        f.Total_price,
        f.Delivery_price,
        f.command_rating,
        f.Is_delivery,
        f.Cycle,
        f.Type,
        f.Mode_pay,
        f.Name_category
    FROM FACT_COMMAND f
    WHERE f.ID_client = ?
    ORDER BY f.DateKey DESC
        """, (id_client,))
        columns = [col[0] for col in cursor.description]
        rows = [dict(zip(columns, row)) for row in cursor.fetchall()]
        conn.close()
        for r in rows:
            if r.get('DateKey'): r['DateKey'] = str(r['DateKey'])
        return jsonify(rows)
    except Exception as e:
        print(f"❌ Erreur commandes: {e}")
        return jsonify({"error": str(e)}), 500

# ══════════════════════════════════════
#  ROUTE — RECOMMANDATIONS IA (MySQL)
# ══════════════════════════════════════

@app.route('/api/recommendations/<int:id_client>', methods=['GET'])
def get_recommendations(id_client):
    if not IA_READY or recommender is None:
        return jsonify({"error": "Modèle IA non disponible"}), 503
    try:
        results = recommender.recommend(id_client)
        return jsonify(results)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

# ══════════════════════════════════════
#  ROUTE — DASHBOARD (SQL Server)
#  ?role=admin | directeur | dispatcheur | analyste
# ══════════════════════════════════════

@app.route('/api/dashboard/metrics', methods=['GET'])
def dashboard_metrics():
    role = request.args.get('role', 'admin')
    try:

        # ── KPIs communs ──
        total_cmd    = dwh_one("SELECT COUNT(*) as total FROM FACT_COMMAND")
        total_clients = dwh_one("SELECT COUNT(DISTINCT ID_client) as total FROM FACT_COMMAND")
        ca_total     = dwh_one("SELECT ROUND(SUM(Total_price), 2) as ca FROM FACT_COMMAND")
        satisfaction = dwh_one("SELECT ROUND(AVG(command_rating), 2) as rating FROM FACT_COMMAND WHERE command_rating IS NOT NULL")

        kpis_base = {
            "total_commandes": total_cmd.get('total', 0),
            "total_clients":   total_clients.get('total', 0),
            "ca_total":        ca_total.get('ca', 0),
            "satisfaction":    satisfaction.get('rating', 0),
        }

        # ── ADMIN — tout voir ──
        if role == 'admin':
            top_categories = dwh_query("""
                SELECT TOP 5 Name_category,
                       COUNT(*) as nb_commandes,
                       ROUND(SUM(Total_price), 2) as ca
                FROM FACT_COMMAND
                WHERE Name_category IS NOT NULL
                GROUP BY Name_category ORDER BY ca DESC
            """)
            livraison = dwh_query("""
                SELECT Is_delivery, COUNT(*) as total
                FROM FACT_COMMAND WHERE Is_delivery IS NOT NULL
                GROUP BY Is_delivery
            """)
            total_produits = dwh_one("SELECT COUNT(DISTINCT ID_product_command) as total FROM FACT_COMMAND")
            return jsonify({
                "role": "admin",
                "kpis": {**kpis_base,
                         "total_produits": total_produits.get('total', 0),
                         "score_ia": 83.7},
                "top_categories": top_categories,
                "livraison_repartition": livraison
            })

        # ── DIRECTEUR — focus CA ──
        elif role == 'directeur':
            ca_livraison = dwh_one("SELECT ROUND(SUM(Delivery_price), 2) as ca FROM FACT_COMMAND")
            total_bonus  = dwh_one("SELECT ROUND(SUM(Bonus), 2) as bonus FROM FACT_COMMAND WHERE Bonus IS NOT NULL")
            ca_service   = dwh_one("SELECT ROUND(SUM(Service_price), 2) as ca FROM FACT_COMMAND WHERE Service_price IS NOT NULL")
            ca_categorie = dwh_query("""
                SELECT TOP 6 Name_category,
                       ROUND(SUM(Total_price), 2) as ca
                FROM FACT_COMMAND WHERE Name_category IS NOT NULL
                GROUP BY Name_category ORDER BY ca DESC
            """)
            mode_pay = dwh_query("""
                SELECT Mode_pay, COUNT(*) as total
                FROM FACT_COMMAND WHERE Mode_pay IS NOT NULL
                GROUP BY Mode_pay ORDER BY total DESC
            """)
            return jsonify({
                "role": "directeur",
                "kpis": {**kpis_base,
                         "ca_livraison": ca_livraison.get('ca', 0),
                         "total_bonus":  total_bonus.get('bonus', 0),
                         "ca_service":   ca_service.get('ca', 0)},
                "ca_par_categorie": ca_categorie,
                "mode_paiement":    mode_pay
            })

        # ── DISPATCHEUR — focus Livraisons ──
        elif role == 'dispatcheur':
            total_liv = dwh_one("""
                SELECT COUNT(*) as total FROM FACT_COMMAND
                WHERE Is_delivery = 'true' OR Is_delivery = '1'
            """)
            ca_livraison = dwh_one("SELECT ROUND(SUM(Delivery_price), 2) as ca FROM FACT_COMMAND")
            today = dwh_one("""
                SELECT COUNT(*) as total FROM FACT_COMMAND
                WHERE CAST(DateKey as date) = CAST(GETDATE() as date)
            """)
            par_cycle = dwh_query("""
                SELECT Cycle, COUNT(*) as total FROM FACT_COMMAND
                WHERE Cycle IS NOT NULL GROUP BY Cycle ORDER BY total DESC
            """)
            par_type = dwh_query("""
                SELECT Type, COUNT(*) as total FROM FACT_COMMAND
                WHERE Type IS NOT NULL GROUP BY Type ORDER BY total DESC
            """)
            return jsonify({
                "role": "dispatcheur",
                "kpis": {**kpis_base,
                         "total_livraisons": total_liv.get('total', 0),
                         "ca_livraison":     ca_livraison.get('ca', 0),
                         "commandes_today":  today.get('total', 0)},
                "par_cycle": par_cycle,
                "par_type":  par_type
            })

        # ── ANALYSTE — focus IA + Data ──
        else:
            total_produits = dwh_one("SELECT COUNT(DISTINCT ID_product_command) as total FROM FACT_COMMAND")
            top_categories = dwh_query("""
                SELECT TOP 5 Name_category,
                       COUNT(*) as nb_commandes,
                       ROUND(AVG(command_rating), 2) as rating_moyen
                FROM FACT_COMMAND WHERE Name_category IS NOT NULL
                GROUP BY Name_category ORDER BY nb_commandes DESC
            """)
            distribution = dwh_query("""
                SELECT CAST(ROUND(command_rating,0) as int) as rating,
                       COUNT(*) as total
                FROM FACT_COMMAND WHERE command_rating IS NOT NULL
                GROUP BY CAST(ROUND(command_rating,0) as int)
                ORDER BY rating
            """)
            return jsonify({
                "role": "analyste",
                "kpis": {**kpis_base,
                         "total_produits": total_produits.get('total', 0),
                         "score_ia": 83.7},
                "top_categories":      top_categories,
                "distribution_rating": distribution
            })

    except Exception as e:
        print(f"❌ Erreur dashboard: {e}")
        return jsonify({"error": str(e)}), 500

# ══════════════════════════════════════
#  ROUTE — STATUT MODÈLE IA
# ══════════════════════════════════════

@app.route('/api/ia/statut', methods=['GET'])
def ia_statut():
    return jsonify({
        "statut":      "actif" if IA_READY else "erreur",
        "model":       "TF-IDF + Cosine Similarity",
        "nb_produits": len(product_df) if IA_READY else 0,
        "nb_clients":  int(df['client_id'].nunique()) if IA_READY else 0,
    })

# ══════════════════════════════════════
#  HOME
# ══════════════════════════════════════

@app.route('/', methods=['GET'])
def home():
    return jsonify({
        "app":    "Thunder Express API",
        "ia":     "✅ Actif" if IA_READY else "❌ Non disponible",
        "routes": {
            "POST /auth/login":               "Login",
            "GET  /api/recommendations/<id>": "Recommandations IA",
            "GET  /api/dashboard/metrics":    "KPIs dashboard par rôle",
            "GET  /api/ia/statut":            "Statut modèle IA"
        }
    })

# ══════════════════════════════════════
#  LANCEMENT
# ══════════════════════════════════════

if __name__ == '__main__':
    print("🚀 Serveur sur http://localhost:5000\n")
    app.run(debug=True, port=5000, use_reloader=False)