"""Nettoyage du dataset collecté par collector_avito_api.py.

Le collecteur renvoie des champs déjà structurés, mais Avito autorise les
vendeurs à saisir N'IMPORTE QUELLE valeur dans le champ prix (1 DH, 1,2
milliard DH...) et dans le kilométrage (0 km sur une voiture de 2015). Ce
script applique des règles explicites et documentées.

Entrée  : data/raw/used_car_ads.csv
Sorties :
  - data/cleaned/used_car_ads_clean.csv  (lignes valides pour la régression)
  - data/cleaned/quarantine.csv          (lignes exclues, avec la raison)

Usage:
    python scraper/clean_dataset.py
    python scraper/clean_dataset.py --input chemin.csv --min-price 20000
"""

import argparse
import sys
from pathlib import Path

import pandas as pd

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = PROJECT_ROOT / "data" / "raw"
CLEANED_DIR = PROJECT_ROOT / "data" / "cleaned"

MIN_PRICE = 20_000
MIN_PLAUSIBLE_PRICE = 15_000
MIN_PLAUSIBLE_PRICE_EXPENSIVE = 50_000
MAX_KM = 500_000
MIN_KM_PER_YEAR = 200
REFERENCE_YEAR = pd.Timestamp.today().year


def flag_rows(df, min_price):
    """Ajoute une colonne 'raison_exclusion' (NaN = ligne valide)."""
    raisons = pd.Series([None] * len(df), index=df.index, dtype="object")

    prix = df["prix"]
    km = df["kilometrage"]
    annee = df["annee"]
    age = (REFERENCE_YEAR - annee).clip(lower=0)

    # Prix symbolique (1 DH, "prix à débattre", annonces de test...).
    raisons = raisons.mask(raisons.isna() & (prix < min_price), "prix_symbolique")

    # Plus de 3 M DH ou montant rond en millions : erreur de saisie
    # fréquente (ex. 34 000 000 au lieu de 340 000).
    raisons = raisons.mask(raisons.isna() & (prix > 3_000_000), "prix_aberrant")
    raisons = raisons.mask(
        raisons.isna() & (prix % 1_000_000 == 0) & (prix > 5_000_000),
        "prix_aberrant",
    )

    # Kilométrage nul sur une voiture qui a roulé.
    raisons = raisons.mask(
        raisons.isna() & (annee <= REFERENCE_YEAR - 1) & (km == 0), "km_nul_ancien"
    )

    # Kilométrage invraisemblable par rapport à l'âge.
    raisons = raisons.mask(raisons.isna() & (km > MAX_KM), "km_hors_bornes")
    raisons = raisons.mask(
        raisons.isna() & (age >= 1) & (km / age < MIN_KM_PER_YEAR), "km_invraisemblable"
    )

    # Prix trop bas pour une voiture très récente (probable acompte ou faute).
    too_cheap_recent = (annee >= REFERENCE_YEAR - 3) & (prix < MIN_PLAUSIBLE_PRICE)
    raisons = raisons.mask(raisons.isna() & too_cheap_recent, "prix_invraisemblable_annee")

    # Entrée dupliquée (même voiture re-publiée sous une autre URL).
    return raisons


def dedupe_mask(df):
    cles = ["marque", "modele", "annee", "kilometrage", "prix", "ville"]
    return df.duplicated(subset=cles, keep="first")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=Path, default=RAW_DIR / "used_car_ads.csv")
    parser.add_argument("--min-price", type=int, default=MIN_PRICE)
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=CLEANED_DIR,
        help="dossier de sortie (clean + quarantine)",
    )
    args = parser.parse_args()

    if not args.input.exists():
        print(f"Fichier introuvable : {args.input}")
        return 1

    df = pd.read_csv(args.input)
    print(f"Lignes lues : {len(df)}")

    df["raison_exclusion"] = flag_rows(df, args.min_price)
    df["raison_exclusion"] = df["raison_exclusion"].where(
        df["raison_exclusion"].notna() | ~dedupe_mask(df), "doublon"
    )

    print("\nRaisons d'exclusion :")
    print(df["raison_exclusion"].value_counts(dropna=False).to_string())

    clean = df[df["raison_exclusion"].isna()].copy()
    quarantine = df[df["raison_exclusion"].notna()].copy()

    clean = clean.drop(columns=["raison_exclusion"])

    args.output_dir.mkdir(parents=True, exist_ok=True)
    clean_path = args.output_dir / "used_car_ads_clean.csv"
    quarantine_path = args.output_dir / "quarantine.csv"
    clean.to_csv(clean_path, index=False)
    quarantine.to_csv(quarantine_path, index=False)

    print(f"\nDataset propre : {len(clean)} lignes -> {clean_path}")
    print(f"Quarantaine     : {len(quarantine)} lignes -> {quarantine_path}")

    prix = clean["prix"]
    print(
        f"\nPrix : min {prix.min():,.0f} | médiane {prix.median():,.0f} "
        f"| max {prix.max():,.0f} DH"
    )
    print(f"Kilométrage manquant : {clean['kilometrage'].isna().sum()}")
    print(f"Marques : {clean['marque'].nunique()} | villes : {clean['ville'].nunique()}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
