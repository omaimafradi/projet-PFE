from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

class SimilarityModel:
    
    def __init__(self):
        
        self.vectorizer = TfidfVectorizer(
            ngram_range=(1, 2),  # sauvgarde les unigrammes et bigrammes
            min_df=1
        )
        self.tfidf_matrix = None
        self.cosine_sim = None

    def fit(self, texts):
        self.tfidf_matrix = self.vectorizer.fit_transform(texts)
        self.cosine_sim = cosine_similarity(self.tfidf_matrix, self.tfidf_matrix) #comparaison de tous les produits entre eux

    def get_similarity_matrix(self):
        return self.cosine_sim #retourne la matrice de similarité cosinus entre les produits