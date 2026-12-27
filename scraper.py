import csv
import time
import requests

PANIER_CIBLE = [
    {"nom": "Coca-Cola Zero", "cat": "Boissons", "unite": "1.5L", "q_nl": "Coca-Cola Zero 1.5l", "q_de": "Coca-Cola Zero"},
    {"nom": "Nutella", "cat": "Épicerie", "unite": "450g", "q_nl": "Nutella 400g", "q_de": "Nutella"},
    {"nom": "Beurre de cacahuète 100%", "cat": "Épicerie", "unite": "350g", "q_nl": "pindakaas 100%", "q_de": "Erdnussmus 100%"},
    {"nom": "Gel Douche Dove", "cat": "Hygiène", "unite": "250ml", "q_nl": "Dove douchegel 250ml", "q_de": "Dove Duschgel 250ml"},
    {"nom": "Dentifrice Colgate", "cat": "Hygiène", "unite": "75ml", "q_nl": "Colgate tandpasta 75ml", "q_de": "Colgate Zahnpasta 75ml"},
    {"nom": "Lessive Ariel", "cat": "Entretien", "unite": "1L/Pods", "q_nl": "Ariel wasmiddel", "q_de": "Ariel Waschmittel"},
]

def get_ah_token():
    try:
        r = requests.post(
            "https://api.ah.nl/mobile-auth/v1/auth/token/anonymous",
            json={"clientId": "appie"},
            headers={
                "User-Agent": "Appie/8.22.3",
                "Content-Type": "application/json",
                "x-application": "AHWEBSHOP",
            },
            timeout=15,
        )
        print("AH Auth:", r.status_code)
        if r.status_code == 200:
            return r.json().get("access_token")
    except Exception as e:
        print("AH Auth erreur:", e)
    return None

def scrape_ah_nl(query, token):
    if not token:
        return ""
    try:
        r = requests.get(
            "https://api.ah.nl/mobile-services/product/search/v2",
            headers={
                "Authorization": f"Bearer {token}",
                "User-Agent": "Appie/8.22.3",
                "x-application": "AHWEBSHOP",
            },
            params={"query": query, "size": 3, "sortOn": "RELEVANCE"},
            timeout=15,
        )
        print(f"AH [{query}]: {r.status_code}")
        if r.status_code != 200:
            return ""
        for p in r.json().get("products", []):
            price = p.get("currentPrice") or p.get("priceBeforeBonus")
            if price:
                return round(float(price), 2)
    except Exception as e:
        print(f"AH erreur [{query}]:", e)
    return ""

def scrape_dm_de(query):
    try:
        r = requests.get(
            "https://product-search.services.dmtech.com/de/search/crawl",
            params={"query": query, "searchType": "product", "pageSize": 3},
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/128.0.0.0 Safari/537.36",
                "Accept": "application/json",
            },
            timeout=15,
        )
        print(f"DM [{query}]: {r.status_code}")
        if r.status_code != 200:
            return ""
        for p in r.json().get("products", []):
            price_obj = p.get("price")
            val = price_obj.get("value") if isinstance(price_obj, dict) else price_obj
            if val:
                return round(float(val), 2)
    except Exception as e:
        print(f"DM erreur [{query}]:", e)
    return ""

def main():
    token = get_ah_token()
    rows = []
    for item in PANIER_CIBLE:
        p_nl = scrape_ah_nl(item["q_nl"], token)
        p_de = scrape_dm_de(item["q_de"])
        print(f"-> {item['nom']} | DE: {p_de} | NL: {p_nl}")
        rows.append([item["nom"], item["cat"], item["unite"], "", p_de, p_nl])
        time.sleep(1.5)  # Pause pour éviter le blocage 403 chez dm

    with open("prix_frontiere.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["nom", "categorie", "unite", "prix_be", "prix_de", "prix_nl"])
        writer.writerows(rows)

if __name__ == "__main__":
    main()

