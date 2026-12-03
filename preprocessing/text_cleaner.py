import re

def clean_text(df):
    df['product_name'] = (df['product_name'].fillna('').str.lower().str.strip())

    
    stop_words = [
        "au", "aux", "de", "la", "le", "les",
        "du", "des", "choix", "avec", "et"
    ]

    pattern = r'\b(' + '|'.join(stop_words) + r')\b'
    df['product_name'] = df['product_name'].str.replace(pattern, '', regex=True) 


    df['product_name'] = df['product_name'].str.replace(r'\s+', ' ', regex=True).str.strip() 

    return df