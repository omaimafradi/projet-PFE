class Recommender:
    def __init__(self, df, product_df, cosine_sim):
        self.df = df
        self.product_df = product_df.reset_index(drop=True)
        self.cosine_sim = cosine_sim

        self.product_id_to_index = {
            pid: idx for idx, pid in enumerate(self.product_df['product_id'])
        }

        self.index_to_product_id = {
            idx: pid for idx, pid in enumerate(self.product_df['product_id'])
        }

    def recommend(self, client_id, top_n=5):

        client_products = self.df[self.df['client_id'] == client_id]['product_id'].unique()

        if len(client_products) == 0:
            return self._fallback(top_n)

        indices = [
            self.product_id_to_index[pid]
            for pid in client_products
            if pid in self.product_id_to_index 
        ]

        if len(indices) == 0:
            return self._fallback(top_n)

        scores = self.cosine_sim[indices].mean(axis=0)
        ranked = sorted(enumerate(scores), key=lambda x: x[1], reverse=True)

        seen_products = set(client_products)
        seen_names = set()

        recommendations = []

        for idx, score in ranked:
            product_id = self.index_to_product_id[idx]
            row = self.product_df.iloc[idx]

            product_name = row['product_name']
            media_path = row['path']
            price = row['price'] 

            if product_id not in seen_products and product_name not in seen_names:

                recommendations.append({
                    "product_id": int(product_id),
                    "product_name": product_name,
                    "score": float(score),
                    "media_path": media_path,
                    "price": float(price) if price is not None else None  
                })

                seen_names.add(product_name)

            if len(recommendations) >= top_n:
                break

        return recommendations

    def _fallback(self, top_n):
        popular_products = (
            self.df.groupby('product_name')
            .size()
            .sort_values(ascending=False)
            .head(top_n)
            .index
        )

        results = []

        for name in popular_products:
            row = self.df[self.df['product_name'] == name].iloc[0]

            results.append({
                "product_id": int(row['product_id']),
                "product_name": name,
                "score": "popular",
                "media_path": row['path'],
                "price": float(row['price']) if row['price'] is not None else None  # ← ajouté
            })


        return results