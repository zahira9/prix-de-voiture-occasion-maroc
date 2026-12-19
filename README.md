# prix-de-voiture-occasion-maroc

Prédiction du prix de voitures d'occasion au Maroc (régression) et segmentation du marché (clustering), avec démo Streamlit.

## Données

Source : **Avito.ma**, section « Voitures d'occasion » (https://www.avito.ma).
Collecte automatisée du **17 décembre 2026**.

| Fichier | Contenu |
|---|---|
| `data/raw/used_car_ads.csv.gz` | 25 008 annonces brutes (avec prix affiché) |
| `data/cleaned/used_car_ads_clean.csv.gz` | 21 991 annonces validées — **0 valeur manquante** sur prix / km / année / marque / ville |
| `data/cleaned/quarantine.csv.gz` | 3 017 annonces exclues + colonne `raison_exclusion` |

Période couverte : **2020–2026**, 31 marques, 201 villes.

### Comment les données sont collectées

Avito publie ses annonces en JSON dans un bloc `__NEXT_DATA__` (Next.js).
Le collecteur lit ces champs structurés au lieu de parser le texte des cartes,
ce qui supprime les erreurs de prix et de kilométrage.

```bash
# Collecte complète (toutes marques, toutes années)
python scraper/collector_avito_api.py

# Collecte ciblée
python scraper/collector_avito_api.py --brands 58,41 --since 2020 --max 25000
```

La recherche Avito est plafonnée à ~30 000 résultats par requête : le collecteur
découpe par **marque × année** (`regdate=2019-2019`) pour contourner la limite.

### Nettoyage

```bash
python scraper/clean_dataset.py
```

Règles appliquées (chacune écrite dans `raison_exclusion`) :
- `prix_symbolique` — prix < 20 000 DH (annonce « à débattre », test)
- `prix_aberrant` — prix > 3 M DH ou montant rond en millions (erreur de saisie)
- `km_nul_ancien` — 0 km sur un véhicule de 2025 ou avant
- `km_hors_bornes` — > 500 000 km
- `km_invraisemblable` — moins de 200 km/an sur un véhicule ancien
- `doublon` — même véhicule re-publié sous une autre URL

## Analyse

```bash
jupyter lab notebooks/
```

1. `01_cleaning.ipynb` — nettoyage historique (pipeline de référence, superseded par `clean_dataset.py`)
2. `02_eda.ipynb` — analyse exploratoire
3. `03_regression.ipynb` — Random Forest sur log(prix), R² ≈ 0,42, MAE ≈ 68 300 DH
4. `04_clustering.ipynb` — segmentation K-Means (prix / âge / kilométrage)

Les notebooks fonctionnent sur les années réellement présentes dans le fichier :
si vous recollectez avec `--since 2010`, les périodes de l'EDA s'adaptent.

## Application

```bash
streamlit run app.py
```

L'app charge les artefacts de `artifacts/` (produits par les notebooks 03 et 04).

## Installation

```bash
pip install -e .
```

Dépendances : pandas, numpy, scikit-learn, scipy, joblib, matplotlib, streamlit, requests.

## Notes méthodologiques

- Les prix sont **ceux affichés par les vendeurs** : prix affiché ≠ prix de vente final.
- La collecte est une **photo à une date donnée** : les annonces vendues disparaissent,
  un nouveau run produit un échantillon différent.
- Les annonces sont un échantillon de l'offre, pas de la population des transactions.
- Données collectées dans un cadre académique ; merci de citer Avito.ma comme source
  et de respecter un rythme de requêtes raisonnable.
