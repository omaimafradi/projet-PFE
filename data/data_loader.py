import pandas as pd  # pour la manipulation des données
from config.db_config import get_connection 

def load_data():
    conn = get_connection()

    query = """
    SELECT 
        l.client_id,
        p.id AS product_id,
        p.name AS product_name,
        p.default_price AS price,
        s.supplier_id,
        
        s.path
    FROM likes l
    JOIN stories s ON l.story_id = s.id
    JOIN product_supplier ps ON s.supplier_id = ps.supplier_id
    JOIN products p ON ps.product_id = p.id;
    """

    df = pd.read_sql(query, conn)
    conn.close()

    return df