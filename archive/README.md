# Archive — ancienne approche (avant décembre 2026)

Ce dossier **fige** la version précédente du projet. Elle n'est plus utilisée,
mais elle est conservée pour deux raisons :

1. **Traçabilité** : le rapport et la soutenance doivent pouvoir expliquer
   *pourquoi* la collecte a été réécrite, avec le code d'origine sous les yeux.
2. **Reproductibilité** : les chiffres cités (« 619 lignes propres »,
   « 39,5 % de prix manquants ») se rattachent à ces fichiers.

**Rien ici n'est exécuté par le pipeline actuel.** Ne pas réutiliser.

---

## Ce que contenait l'ancienne approche

### `ancien_scraper/` — collecte par lecture du texte des cartes

| Fichier | Rôle |
|---|---|
| `main_scraper.py` | Point d'entrée |
| `browser.py` | Lance Playwright/Chromium |
| `collector.py` | Pagination, sauvegarde CSV |
| `parser.py` | **Extrait prix/km/marque par regex sur le texte des cartes** |
| `config.py` | URLs, `MAX_PAGES`, schéma CSV (8 colonnes) |
| `kilometrage_hotfix.py` | Rattrape les km concaténés avec l'année |

**Pourquoi cette approche a été abandonnée**

Le prix et le kilométrage étaient lus dans le *texte* rendu de chaque carte :

```python
price_match = re.search(r"([\d][\d\s\u202f,]*)\s*DH(?!\s*/\s*mois)", full_text)
```

Trois défauts structurels :

1. La regex échoue dès que le format change (paiement mensuel, « milliers de
   DH », prix absent de la carte) → **39,5 % de prix manquants**.
2. La marque était cherchée dans une liste de 29 noms → **24,1 % de marques
   manquantes** (les titres n'indiquent souvent que le modèle).
3. Le kilométrage de la carte se retrouvait collé à l'année
   (`2022120000`), d'où le script `kilometrage_hotfix.py` qui **devinait** la
   valeur — une correction qui invente de la donnée.

Résultat : 1 073 annonces brutes → **619 lignes propres → 498 lignes
complètes**.

### `anciens_notebooks/` — l'ancien `01_cleaning.ipynb`

Il contenait les étapes de rattrapage devenues inutiles : récupération du
kilométrage par concaténation, alias de marques par regex
(`r"mercedes|mercides|\bclasse [a-z]\b..."`), classification manuelle des prix
erronés. Chacune corrigeait un symptôme de la couche de collecte.

### `anciennes_donnees/` — le dataset d'origine

`used_car_ads_km_fixed.csv` : 1 073 annonces, 8 colonnes, avec la colonne de
diagnostic `km_recovery_status`.

---

## Ce qui remplace cette approche

| Ancien | Nouveau | Gain |
|---|---|---|
| `parser.py` (regex sur texte) | `scraper/collector_avito_api.py` (JSON `__NEXT_DATA__`) | 0 % de prix manquant |
| `kilometrage_hotfix.py` (devine) | Supprimé — le km est un champ typé | 0 % de km manquant |
| Alias de marques par regex | La marque vient du **filtre de recherche** Avito | 0 % de marque manquante |
| 1 073 annonces | **25 008 annonces** | ×23 |
| 498 lignes complètes | **21 991 lignes complètes** | ×44 |

Voir `README.md` et `notebooks/01_cleaning.ipynb` pour la chaîne actuelle.
