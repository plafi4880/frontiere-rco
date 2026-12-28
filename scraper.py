import csv
import re
import time
import requests

PANIER_CIBLE = [
    {"nom": "Coca-Cola Zero", "cat": "Boissons", "unite": "1.5L", "q_nl": "Coca-Cola zero sugar 1.5", "q_de": ""},
    {"nom": "Nutella", "cat": "Épicerie", "unite": "450g", "q_nl": "Nutella 400g", "q_de": ""},
    {"nom": "Beurre de cacahuète 100%", "cat": "Épicerie", "unite": "350g", "q_nl": "pindakaas 100%", "q_de": "Erdnussmus"},
    {"nom": "Gel Douche Dove", "cat": "Hygiène", "unite": "250ml", "q_nl": "Dove douchecreme", "q_de": "Dove Duschgel 250ml"},
    {"nom": "Dentifrice Colgate", "cat": "Hygiène", "unite": "75ml", "q_nl": "Colgate tandpasta 75ml", "q_de": "Colgate Zahnpasta 75ml"},
    {"nom": "Lessive Ariel", "cat": "Entretien", "unite": "1L/Pods", "q_nl": "Ariel wasmiddel", "q_de": "Ariel Waschmittel"},
]

MOTS_LOTS = ("voordeel", "multipack", "box", "bundel", "tray", "krat", "duopack", "trio", "set")
REGEX_LOTS = re.compile(r"\b([2-9]|[1-9]\d)\s*(-?pack|x|st\.?|stuks|flessen|tubes)\b", re.IGNORECASE)

def extraire_prix_dm(obj):
    if isinstance(obj, (int, float)) and 0.1 < obj < 200:
        return round(float(obj), 2)
    if isinstance(obj, str):
        m = re.search(r"(\d+[.,]\d{2})", obj)
        if m:
            return round(float(m.group(1).replace(",", ".")), 2)
    if isinstance(obj, dict):
        # Priorité au prix courant dans tileData (on ignore basePrice = prix au litre/kg)
        for cle in ("current", "price", "value", "amount", "formattedValue"):
            if cle in obj:
                res = extraire_prix_dm(obj[cle])
                if res:
                    return res
    return None

def get_ah_token():
    try:
        r = requests.post(
            "https://api.ah.nl/mobile-auth/v1/auth/token/anonymous",
            json={"clientId": "appie"},
            headers={"User-Agent": "Appie/8.22.3", "Content-Type": "application/json", "x-application": "AHWEBSHOP"},
            timeout=15,
        )
        if r.status_code == 200:
            return r.json().get("access_token")
    except Exception as e:
        print("AH Auth erreur:", e)
    return None

def scrape_ah_nl(query, token):
    if not token or not query:
        return ""
    try:
        r = requests.get(
            "https://api.ah.nl/mobile-services/product/search/v2",
            headers={"Authorization": f"Bearer {token}", "User-Agent": "Appie/8.22.3", "x-application": "AHWEBSHOP"},
            params={"query": query, "size": 15, "sortOn": "RELEVANCE"},
            timeout=15,
        )
        if r.status_code != 200:
            return ""
        products = r.json().get("products", [])
        for p in products:
            titre = p.get("title", "")
            unite = p.get("salesUnitSize", "")
            texte = f"{titre} {unite}".lower()
            if any(mot in texte for mot in MOTS_LOTS) or REGEX_LOTS.search(texte):
                continue
            price = p.get("currentPrice") or p.get("priceBeforeBonus")
            if price:
                print(f"  AH retenu: {titre} ({unite}) = {price}")
                return round(float(price), 2)
        for p in products:
            price = p.get("currentPrice") or p.get("priceBeforeBonus")
            if price:
                return round(float(price), 2)
    except Exception as e:
        print(f"AH erreur [{query}]:", e)
    return ""

def scrape_dm_de(session, query):
    if not query:
        return ""
    for tentative in range(2):
        try:
            r = session.get(
                "https://product-search.services.dmtech.com/de/search/crawl",
                params={"query": query, "searchType": "product", "pageSize": 5},
                timeout=15,
            )
            print(f"DM [{query}]: {r.status_code}")
            if r.status_code == 429 and tentative == 0:
                time.sleep(12)
                continue
            if r.status_code != 200:
                return ""
            for p in r.json().get("products", []):
                val = extraire_prix_dm(p.get("tileData", {}).get("price"))
                if val:
                    print(f"  DM retenu: {p.get('title', '')} = {val}")
                    return val
            return ""
        except Exception as e:
            print(f"DM erreur [{query}]:", e)
            return ""
    return ""

def main():
    token = get_ah_token()
    dm_session = requests.Session()
    dm_session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
        "Accept": "application/json, text/plain, */*",
        "Accept-Language": "de-DE,de;q=0.9",
        "Origin": "https://www.dm.de",
        "Referer": "https://www.dm.de/",
    })

    rows = []
    for item in PANIER_CIBLE:
        p_nl = scrape_ah_nl(item["q_nl"], token)
        p_de = scrape_dm_de(dm_session, item["q_de"])
        print(f"-> {item['nom']} | DE: {p_de} | NL: {p_nl}")
        rows.append([item["nom"], item["cat"], item["unite"], "", p_de, p_nl])
        if item["q_de"]:
            time.sleep(6)

    with open("prix_frontiere.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f, delimiter=";")
        writer.writerow(["nom", "categorie", "unite", "prix_be", "prix_de", "prix_nl"])
        writer.writerows(rows)

if __name__ == "__main__":
    main()
