<#
    installer.ps1 -- Installe la nouvelle version du projet dans votre clone local.

    Usage :
        1. Modifiez la variable $dst ci-dessous avec le chemin de VOTRE clone.
        2. Ouvrez PowerShell dans le dossier contenant ce script.
        3. .\installer.ps1

    Le script :
      - deplace les anciens fichiers dans archive/ (rien n'est perdu),
      - copie les fichiers corriges,
      - affiche git status pour verification AVANT tout commit.

    Aucun commit ni push n'est effectue : vous validez.
#>

# ============================================================
#  A MODIFIER : chemin de votre clone local
# ============================================================
$dst = "C:\chemin\vers\prix-de-voiture-occasion-maroc"
# ============================================================

# Dossier source : celui qui contient ce script, ou ./repo s'il existe.
$src = $PSScriptRoot
if (-not (Test-Path (Join-Path $src "app.py"))) {
    $src = Join-Path (Get-Location) "repo"
}
if (-not (Test-Path (Join-Path $src "app.py"))) {
    Write-Host "ERREUR : fichiers source introuvables (app.py)." -ForegroundColor Red
    exit 1
}

$erreurs = 0

Write-Host ""
Write-Host "=== Installation du nouveau pipeline ===" -ForegroundColor Cyan
Write-Host "Source      : $src"
Write-Host "Destination : $dst"
Write-Host ""

if (-not (Test-Path $dst)) {
    Write-Host "ERREUR : le dossier destination n'existe pas." -ForegroundColor Red
    Write-Host "Modifiez la variable dst en haut de ce script." -ForegroundColor Yellow
    exit 1
}

if (-not (Test-Path (Join-Path $dst ".git"))) {
    Write-Host "ATTENTION : ce dossier n'est pas un depot git." -ForegroundColor Yellow
    $reponse = Read-Host "Continuer quand meme ? (o/n)"
    if ($reponse -ne "o") { exit 1 }
}

Write-Host "--- 1/4  Archivage de l'ancien travail ---" -ForegroundColor Cyan

$anciens = @(
    @{ src = "scraper\browser.py";            dst = "archive\ancien_scraper\browser.py" },
    @{ src = "scraper\parser.py";             dst = "archive\ancien_scraper\parser.py" },
    @{ src = "scraper\collector.py";          dst = "archive\ancien_scraper\collector.py" },
    @{ src = "scraper\config.py";             dst = "archive\ancien_scraper\config.py" },
    @{ src = "scraper\main_scraper.py";       dst = "archive\ancien_scraper\main_scraper.py" },
    @{ src = "scraper\kilometrage_hotfix.py"; dst = "archive\ancien_scraper\kilometrage_hotfix.py" },
    @{ src = "data\raw\used_car_ads_km_fixed.csv";     dst = "archive\anciennes_donnees\used_car_ads_km_fixed.csv" },
    @{ src = "data\raw\used_car_ads_synthetic_10.csv"; dst = "archive\anciennes_donnees\used_car_ads_synthetic_10.csv" },
    @{ src = "data\cleaned\used_car_ads_clean.csv";    dst = "archive\anciennes_donnees\used_car_ads_clean_ancienne_version.csv" }
)

foreach ($f in $anciens) {
    $chemin = Join-Path $dst $f.src
    if (Test-Path $chemin) {
        $cible = Join-Path $dst $f.dst
        New-Item -ItemType Directory -Path (Split-Path $cible) -Force | Out-Null
        Move-Item $chemin $cible -Force
        Write-Host "  archive : $($f.src)" -ForegroundColor Gray
    }
}

Write-Host "--- 2/4  Copie des fichiers corriges ---" -ForegroundColor Cyan

$nouveaux = @(
    "app.py",
    "pyproject.toml",
    "README.md",
    "scraper\__init__.py",
    "scraper\collector_avito_api.py",
    "scraper\clean_dataset.py",
    "notebooks\01_cleaning.ipynb",
    "notebooks\02_eda.ipynb",
    "notebooks\03_regression.ipynb",
    "notebooks\04_clustering.ipynb",
    "data\raw\used_car_ads.csv.gz",
    "data\cleaned\used_car_ads_clean.csv.gz",
    "data\cleaned\quarantine.csv.gz",
    "artifacts\regression\modele_prix.joblib",
    "artifacts\regression\metadata.json",
    "artifacts\clustering\pipeline_kmeans.joblib",
    "artifacts\clustering\segments.json",
    "archive\README.md"
)

foreach ($f in $nouveaux) {
    $origine = Join-Path $src $f
    if (-not (Test-Path $origine)) {
        Write-Host "  MANQUANT : $f" -ForegroundColor Yellow
        $erreurs++
        continue
    }
    $cible = Join-Path $dst $f
    New-Item -ItemType Directory -Path (Split-Path $cible) -Force | Out-Null
    Copy-Item $origine $cible -Force
    Write-Host "  copie : $f" -ForegroundColor Gray
}

Write-Host "--- 3/4  Verification ---" -ForegroundColor Cyan

Push-Location $dst
try {
    $statut = @(git status --porcelain)
    Write-Host "  $($statut.Count) fichier(s) modifie(s) ou ajoute(s)"
} finally {
    Pop-Location
}

if ($erreurs -gt 0) {
    Write-Host "  $erreurs fichier(s) source manquant(s)." -ForegroundColor Yellow
}

Write-Host "--- 4/4  Pret ---" -ForegroundColor Cyan
Write-Host ""
Write-Host "Rien n'a ete commite. Etapes suivantes :" -ForegroundColor White
Write-Host ""
Write-Host "  cd `"$dst`"" -ForegroundColor Gray
Write-Host "  git status                  # relire les changements" -ForegroundColor Gray
Write-Host "  python -m pip install -e .  # installer les dependances" -ForegroundColor Gray
Write-Host "  git add -A" -ForegroundColor Gray
Write-Host "  git commit -m `"Collecte JSON Avito + 22k annonces propres`"" -ForegroundColor Gray
Write-Host "  git push" -ForegroundColor Gray
Write-Host ""
