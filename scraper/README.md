# ImmobilienScout24 Scraper + Claude Analyse

Scrape Immobilieninserate von IS24 und lass Claude sie als Immobilieninvestor analysieren.

## Setup

```bash
cd scraper
pip install -r requirements.txt

# API-Key setzen
cp .env.example .env
# .env bearbeiten und ANTHROPIC_API_KEY eintragen
```

## Verwendung

### Einzelnes Exposé analysieren
```bash
python main.py expose --url https://www.immobilienscout24.de/expose/123456789
```

Mit Kontext für Claude:
```bash
python main.py expose \
  --url https://www.immobilienscout24.de/expose/123456789 \
  --context "Ich suche eine Kapitalanlage mit mind. 4% Bruttorendite in München" \
  --metrics
```

### Suche + Portfolio-Analyse
```bash
python main.py search \
  --city Berlin \
  --type wohnung-kaufen \
  --max-price 500000 \
  --min-rooms 3 \
  --pages 3 \
  --investor-profile "Kapitalanleger, Ziel 4% Rendite, keine Sanierungsobjekte"
```

### Gespeicherte Exposés vergleichen
```bash
python main.py compare \
  --file data/Berlin_wohnung-kaufen_20240101_120000.json \
  --investor-profile "Eigennutzer, Familie mit 2 Kindern, Budget 600k"
```

### Nur scrapen (ohne Claude)
```bash
python main.py search --city Hamburg --type haus-kaufen --no-analyze
```

## Ausgabe

- Exposé-Daten werden als JSON in `data/` gespeichert
- Claude-Analysen werden als Markdown in `data/analyse_*.md` gespeichert

## Was Claude analysiert

**Einzelanalyse:**
- Preisbewertung (Preis/m² vs. Markt)
- Renditepotenzial
- Stärken und Risiken
- Kaufempfehlung

**Portfolio-Vergleich:**
- Ranking aller Objekte
- Vergleichstabelle
- Top-Empfehlung mit Begründung

## Hinweis

Dieses Tool ist für private Investitionsrecherche gedacht.
Bitte respektiere IS24's Nutzungsbedingungen und nutze angemessene Pausen zwischen Anfragen.
