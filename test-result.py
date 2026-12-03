import pandas as pd
import sys
sys.path.insert(0, './recommender_system')

from data.data_loader import load_data
from preprocessing.text_cleaner import clean_text
from models.similarity_model import SimilarityModel

# ══════════════════════════
# CAPTURE 1 — Avant nettoyage
# ══════════════════════════
print("=" * 50)
print("AVANT NETTOYAGE :")
print("=" * 50)
df = load_data()
print(df['product_name'].head(10))

# ══════════════════════════
# CAPTURE 2 — Après nettoyage
# ══════════════════════════
print("\n" + "=" * 50)
print("APRÈS NETTOYAGE :")
print("=" * 50)
df = clean_text(df)
print(df['product_name'].head(10))

# ══════════════════════════
# CAPTURE 3 — Agrégation
# ══════════════════════════
print("\n" + "=" * 50)                                             
print("DATAFRAME APRÈS AGRÉGATION :")
print("=" * 50)
product_df = (
    df.groupby(
        'product_name',
        as_index=False
    )
    .agg({
        'product_id':  'first',
        'supplier_id': 'first',
        'path':        'first'
    })
)
print(product_df.head(10).to_string())

# ══════════════════════════
# CAPTURE 4 — Feature text
# ══════════════════════════
print("\n" + "=" * 50)
print("FEATURE TEXT ENRICHI :")
print("=" * 50)
product_df['text'] = (
    product_df['product_name'] +
    " supplier_" +
    product_df['supplier_id'].astype(str)
)
print(product_df[
    ['product_name', 'supplier_id', 'text']
].head(10).to_string())

# ══════════════════════════
# CAPTURE 5 — Matrice TF-IDF
# ══════════════════════════
print("\n" + "=" * 50)
print("MATRICE TF-IDF (extrait) :")
print("=" * 50)
model = SimilarityModel()
model.fit(product_df['text'])

from sklearn.feature_extraction.text \
    import TfidfVectorizer

vectorizer = TfidfVectorizer(
    ngram_range=(1, 2),
    min_df=1
)
tfidf_matrix = vectorizer.fit_transform(
    product_df['text']
)

tfidf_df = pd.DataFrame(
    tfidf_matrix.toarray(),
    columns=vectorizer\
        .get_feature_names_out(),
    index=product_df['product_name']
)

print(tfidf_df.iloc[:5, :6].to_string())
# Ajouter dans test_results.py

# ══════════════════════════
# Matrice similarité cosinus
# ══════════════════════════
cosine_sim = model.get_similarity_matrix()

sim_df = pd.DataFrame(
    cosine_sim[:8, :8],
    index=product_df['product_name'][:8],
    columns=product_df['product_name'][:8]
)
print("\n" + "="*50)
print("MATRICE SIMILARITÉ COSINUS :")
print("="*50)
print(sim_df.round(3).to_string())

# ══════════════════════════
# Test recommandations
# ══════════════════════════
from recommender.recommender_engine \
    import Recommender

recommender = Recommender(
    df, product_df, cosine_sim
)

print("\n" + "="*50)
print("RECOMMANDATIONS CLIENT EXISTANT :")
print("="*50)
results = recommender.recommend(
    client_id=54, top_n=5
)
for r in results:
    print(f"→ {r['product_name']} "
          f"(score: {r['score']:.3f})")

print("\n" + "="*50)
print("RECOMMANDATIONS CLIENT INCONNU :")
print("(fallback — produits populaires)")
print("="*50)
results_fallback = recommender.recommend(
    client_id=99999, top_n=5
)
for r in results_fallback:
    print(f"→ {r['product_name']} "
          f"(score: {r['score']})")
    