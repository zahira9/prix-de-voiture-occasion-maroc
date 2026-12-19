"""Collecteur Avito (voitures d'occasion) basé sur les données __NEXT_DATA__.

L'ancien scraper lisait le texte des cartes, d'où un prix manquant sur ~40 %
des annonces (paiement mensuel, "milliers de DH", etc.) et des kilométrages
concaténés avec l'année. Avito publie en fait toutes les annonces en JSON
dans un bloc __NEXT_DATA__ (Next.js) : prix, kilométrage, année, ville, boîte,
carburant et équipements y sont des champs structurés.

La liste de recherche est plafonnée (~30 000 résultats par requête). Pour
dépasser cette limite, on découpe par marque puis par année (ex. Volkswagen
2019). Chaque page renvoie ~38 annonces.

Usage:
    python scraper/collector_avito_api.py                      # toutes marques, toutes années
    python scraper/collector_avito_api.py --brands 58,41
    python scraper/collector_avito_api.py --since 2010 --max 20000
    python scraper/collector_avito_api.py --pages 10 --min-delay 2 --max-delay 5
"""

import argparse
import csv
import json
import random
import re
import sys
import time
from datetime import date, datetime
from pathlib import Path
from urllib.parse import urlencode

import requests

PROJECT_ROOT = Path(__file__).resolve().parent.parent
OUTPUT_FILE = PROJECT_ROOT / "data" / "raw" / "used_car_ads.csv"

BASE_URL = "https://www.avito.ma/fr/maroc/voitures_d_occasion-%C3%A0_vendre"

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/131.0 Safari/537.36"
    ),
    "Accept-Language": "fr-FR,fr;q=0.9",
}

CSV_COLUMNS = [
    "marque",
    "modele",
    "annee",
    "ville",
    "kilometrage",
    "prix",
    "boite",
    "carburant",
    "equipements",
    "type_vendeur",
    "url_annonce",
    "titre_annonce",
    "date_collecte",
]

URL_RE = r'href="(https://www\.avito\.ma/fr/[^"]*voitures_d_occasion/[^"]*?\.htm)"'


def extract_next_data(html):
    match = re.search(
        r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>',
        html,
        re.S,
    )
    if not match:
        raise ValueError("Bloc __NEXT_DATA__ introuvable (structure de page changée ?)")
    return json.loads(match.group(1))


def fetch_page(page_number, query_params, session):
    """Retourne (total, ads) pour une page de résultat donnée."""
    params = {"ad_options": "has_price", "o": page_number, **query_params}
    response = session.get(
        f"{BASE_URL}?{urlencode(params)}", headers=HEADERS, timeout=30
    )

    if response.status_code == 403:
        raise PermissionError("Avito a renvoyé HTTP 403 (accès refusé).")
    response.raise_for_status()

    data = extract_next_data(response.text)
    search = data["props"]["pageProps"]["componentProps"]["facetedSearchResponse"]

    urls = {
        u.rsplit("_", 1)[-1][:-4]: u for u in re.findall(URL_RE, response.text)
    }

    ads = []
    for ad in search["ads"]["details"]:
        ad = dict(ad)
        ad["url_annonce"] = urls.get(ad["listId"])
        ads.append(ad)

    return search["count"]["total"], ads


def get_param(ad, param_id):
    for param in ad["params"]["secondary"] or []:
        if param["id"] == param_id:
            return param
    return None


def model_from_url(url, brand_name):
    """Slug d'URL -> modèle lisible (ex: Dacia_Sandero_2024_106000KM_58969509)."""
    if not url:
        return None
    slug = url.rsplit("/", 1)[-1][:-4]
    slug = slug.rsplit("_", 1)[0]  # retire l'id d'annonce
    words = []
    for part in slug.split("_"):
        if re.fullmatch(r"\d+", part):
            break
        words.append(part)
        if len(words) > 4:
            break
    modele = " ".join(words).strip()
    if brand_name:
        first_word = brand_name.split()[0].lower()
        if modele.lower().startswith(first_word):
            modele = modele[len(first_word):].strip()
    return modele or None


def parse_ad(ad, brand_name):
    """Transforme une annonce Avito en ligne du dataset."""
    price = ad["price"]["withoutCurrency"] if ad.get("price") else None
    monthly = (
        ad["monthlyPayment"]["withoutCurrency"]
        if ad.get("monthlyPayment")
        else None
    )

    # Garde-fou: une mensualité de financement ne doit jamais devenir le prix.
    if price is not None and monthly is not None and price == monthly:
        price = None

    regdate = get_param(ad, "regdate")
    mileage = get_param(ad, "mileage_exact")
    bv = get_param(ad, "bv")
    fuel = get_param(ad, "fuel")

    extra = ad["params"].get("extra") or []
    equipements = ";".join(e["name"] for e in extra) if extra else None

    location = ad.get("location") or {}
    city = (location.get("city") or {}).get("name")

    return {
        "marque": brand_name,
        "modele": model_from_url(ad.get("url_annonce"), brand_name),
        "annee": int(regdate["textValue"]) if regdate else None,
        "ville": city,
        "kilometrage": mileage["numericValue"] if mileage else None,
        "prix": price,
        "boite": bv.get("textValue") if bv else None,
        "carburant": fuel.get("textValue") if fuel else None,
        "equipements": equipements,
        "type_vendeur": ad.get("sellerType"),
        "url_annonce": ad.get("url_annonce"),
        "titre_annonce": ad["title"],
        "date_collecte": date.today().isoformat(),
    }


def get_search_config(session):
    """Retourne (marques [(clé, nom)], année min, année max)."""
    response = session.get(BASE_URL, headers=HEADERS, timeout=30)
    response.raise_for_status()
    data = extract_next_data(response.text)
    filters = data["props"]["pageProps"]["componentProps"][
        "facetedSearchResponse"
    ]["filters"]

    brands = []
    regdate = None
    for f in filters:
        if f["key"] == "brand":
            brands = [(v["key"], v["value"]) for v in f["values"]]
        elif f["key"] == "regdate":
            regdate = f

    min_year = int(regdate["min"]) if regdate and regdate.get("min") else 1980
    max_year = (
        int(regdate["max"]) if regdate and regdate.get("max") else date.today().year
    )
    return brands, min_year, max_year


def collect(brands, years, max_pages, max_records=0, delay_range=(3.0, 7.0)):
    session = requests.Session()
    records = {}

    def is_done():
        return bool(max_records) and len(records) >= max_records

    for brand_key, brand_name in brands:
        for year in years:
            if is_done():
                return list(records.values())

            # regdate=X-X cible exactement une année-modèle (regdate=X seul
            # renvoie aussi les années postérieures).
            query = {"brand": brand_key, "regdate": f"{year}-{year}"}
            total = None

            for page_number in range(1, max_pages + 1):
                if is_done():
                    return list(records.values())

                try:
                    total, ads = fetch_page(page_number, query, session)
                except PermissionError as error:
                    print(f"{error} — arrêt de la collecte.")
                    return list(records.values())
                except Exception as error:  # noqa: BLE001
                    print(f"  {brand_name} {year} page {page_number}: {error}")
                    break

                if not ads:
                    break

                new = 0
                for ad in ads:
                    record = parse_ad(ad, brand_name)
                    key = record["url_annonce"] or f"{brand_name}-{ad['listId']}"
                    if key in records:
                        continue
                    records[key] = record
                    new += 1

                if new == 0:
                    break

                time.sleep(random.uniform(*delay_range))

            if total:
                print(
                    f"{brand_name} {year}: {total} annonces avec prix "
                    f"— cumul {len(records)}"
                )

    return list(records.values())


def save_to_csv(records, output_file=None):
    output_file = output_file or OUTPUT_FILE

    if not records:
        print("Aucune annonce à sauvegarder.")
        return

    output_file.parent.mkdir(parents=True, exist_ok=True)

    existing = {}
    if output_file.exists():
        with output_file.open("r", newline="", encoding="utf-8-sig") as file:
            for row in csv.DictReader(file):
                existing[row["url_annonce"]] = row

    for record in records:
        existing[record["url_annonce"]] = record

    with output_file.open("w", newline="", encoding="utf-8-sig") as file:
        writer = csv.DictWriter(file, fieldnames=CSV_COLUMNS)
        writer.writeheader()
        writer.writerows(existing.values())

    print(f"\nDataset sauvegardé: {len(existing)} annonces uniques dans {output_file}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--pages", type=int, default=50, help="pages max par (marque, année)"
    )
    parser.add_argument(
        "--brands", type=str, default=None, help="clés de marques, séparées par des virgules"
    )
    parser.add_argument("--since", type=int, default=1980, help="année minimum")
    parser.add_argument(
        "--max", type=int, default=0, help="nombre total max d'annonces (0 = illimité)"
    )
    parser.add_argument("--min-delay", type=float, default=3.0)
    parser.add_argument("--max-delay", type=float, default=7.0)
    parser.add_argument("--output", type=Path, default=OUTPUT_FILE)
    args = parser.parse_args()

    session = requests.Session()
    brands, min_year, max_year = get_search_config(session)

    if args.brands:
        wanted = set(args.brands.split(","))
        brands = [b for b in brands if str(b[0]) in wanted]

    years = list(range(max(args.since, min_year), max_year + 1))

    print(
        f"{len(brands)} marques × {len(years)} années "
        f"({years[0]}-{years[-1]}), {args.pages} pages max/combinaison"
    )

    records = collect(
        brands,
        years,
        args.pages,
        max_records=args.max,
        delay_range=(args.min_delay, args.max_delay),
    )
    save_to_csv(records, args.output)
    print(f"Collecte terminée à {datetime.now().isoformat(timespec='seconds')}")


if __name__ == "__main__":
    sys.exit(main())
