#!/usr/bin/env python3
"""
ImmobilienScout24 Scraper + Claude Analyzer — CLI

Examples:
  # Suche und analysiere Wohnungen in Berlin bis 400k
  python main.py search --city Berlin --type wohnung-kaufen --max-price 400000

  # Analysiere ein einzelnes Exposé direkt per URL
  python main.py expose --url https://www.immobilienscout24.de/expose/123456789

  # Portfoliovergleich aus einer gespeicherten JSON-Datei
  python main.py compare --file data/Berlin_wohnung-kaufen.json

  # Nur scrapen, kein Claude (spart API-Kosten)
  python main.py search --city München --type haus-kaufen --no-analyze
"""
import argparse
import json
import logging
import os
import sys
from datetime import datetime
from pathlib import Path

from config import OUTPUT_DIR
from scraper import IS24Scraper, Expose
from analyzer import IS24Analyzer

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)


def ensure_output_dir() -> Path:
    path = Path(OUTPUT_DIR)
    path.mkdir(parents=True, exist_ok=True)
    return path


def save_exposes(exposes: list[Expose], filename: str) -> Path:
    out_dir = ensure_output_dir()
    filepath = out_dir / filename
    data = [e.to_dict() for e in exposes]
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    log.info("Gespeichert: %s (%d Exposés)", filepath, len(exposes))
    return filepath


def load_exposes(filepath: str) -> list[Expose]:
    with open(filepath, encoding="utf-8") as f:
        data = json.load(f)
    exposes = []
    for d in data:
        e = Expose()
        for k, v in d.items():
            if hasattr(e, k):
                setattr(e, k, v)
        exposes.append(e)
    return exposes


# ---------------------------------------------------------------------------
# Sub-commands
# ---------------------------------------------------------------------------

def cmd_search(args):
    scraper = IS24Scraper()
    log.info("Suche: %s in %s (max. %s €, %s Seiten)",
             args.type, args.city, args.max_price or "kein Limit", args.pages)

    exposes = scraper.search(
        city=args.city,
        property_type=args.type,
        max_price=args.max_price,
        min_price=args.min_price,
        min_rooms=args.min_rooms,
        min_area=args.min_area,
        max_pages=args.pages,
    )

    if not exposes:
        print("Keine Exposés gefunden.")
        return

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"{args.city}_{args.type}_{timestamp}.json"
    save_exposes(exposes, filename)
    print(f"\n{len(exposes)} Exposés gespeichert in: {OUTPUT_DIR}/{filename}")

    if not args.no_analyze:
        _run_portfolio_analysis(exposes, args.investor_profile)


def cmd_expose(args):
    scraper = IS24Scraper()
    log.info("Scrape Exposé: %s", args.url)
    expose = scraper.fetch_expose(args.url)

    print("\n" + "=" * 60)
    print(f"Exposé: {expose.title}")
    print(f"Preis:  {expose.price:,.0f} €" if expose.price else "Preis:  n/a")
    print(f"Fläche: {expose.living_area_sqm} m²" if expose.living_area_sqm else "")
    print(f"Zimmer: {expose.rooms}" if expose.rooms else "")
    print(f"Adresse: {expose.address}")
    print("=" * 60)

    if not args.no_analyze:
        analyzer = IS24Analyzer()
        analysis = analyzer.analyze_single(expose, extra_context=args.context or "")
        print("\n### Claude-Analyse\n")
        print(analysis)

        if args.metrics:
            print("\n### Kennzahlen (JSON)\n")
            metrics = analyzer.extract_key_metrics(expose)
            print(json.dumps(metrics, ensure_ascii=False, indent=2))


def cmd_compare(args):
    exposes = load_exposes(args.file)
    log.info("%d Exposés geladen aus %s", len(exposes), args.file)

    if not exposes:
        print("Keine Exposés in der Datei gefunden.")
        return

    analyzer = IS24Analyzer()
    analysis = analyzer.analyze_portfolio(exposes, investor_profile=args.investor_profile or "")
    print("\n### Portfolio-Analyse durch Claude\n")
    print(analysis)


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def _run_portfolio_analysis(exposes: list[Expose], investor_profile: str = ""):
    try:
        analyzer = IS24Analyzer()
    except ValueError as e:
        log.warning("Claude-Analyse übersprungen: %s", e)
        return

    print("\n### Portfolio-Analyse durch Claude\n")
    analysis = analyzer.analyze_portfolio(exposes, investor_profile=investor_profile)
    print(analysis)

    # Also save analysis as text file
    out_dir = ensure_output_dir()
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    analysis_file = out_dir / f"analyse_{timestamp}.md"
    with open(analysis_file, "w", encoding="utf-8") as f:
        f.write("# ImmobilienScout24 Portfolio-Analyse\n\n")
        f.write(f"Datum: {datetime.now().strftime('%d.%m.%Y %H:%M')}\n\n")
        f.write(analysis)
    print(f"\nAnalyse gespeichert: {analysis_file}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="IS24 Scraper + Claude Investor-Analyse",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    # -- search --
    p_search = sub.add_parser("search", help="Suche und scrape Inserate")
    p_search.add_argument("--city", required=True, help="Stadt, z.B. Berlin")
    p_search.add_argument("--type", default="wohnung-kaufen",
                          choices=["wohnung-kaufen", "haus-kaufen", "wohnung-mieten",
                                   "haus-mieten", "grundstueck-kaufen"],
                          help="Immobilientyp (default: wohnung-kaufen)")
    p_search.add_argument("--max-price", type=int, default=None, help="Maximalpreis in €")
    p_search.add_argument("--min-price", type=int, default=None, help="Mindestpreis in €")
    p_search.add_argument("--min-rooms", type=float, default=None, help="Mindestzimmeranzahl")
    p_search.add_argument("--min-area", type=float, default=None, help="Mindestfläche in m²")
    p_search.add_argument("--pages", type=int, default=3, help="Anzahl Ergebnisseiten (default: 3)")
    p_search.add_argument("--no-analyze", action="store_true", help="Nur scrapen, keine Claude-Analyse")
    p_search.add_argument("--investor-profile", default="", help="Dein Investoren-Profil für Claude")

    # -- expose --
    p_expose = sub.add_parser("expose", help="Einzelnes Exposé analysieren")
    p_expose.add_argument("--url", required=True, help="IS24 Exposé-URL")
    p_expose.add_argument("--no-analyze", action="store_true", help="Nur scrapen")
    p_expose.add_argument("--context", default="", help="Zusätzlicher Kontext für Claude")
    p_expose.add_argument("--metrics", action="store_true", help="Strukturierte Kennzahlen ausgeben")

    # -- compare --
    p_compare = sub.add_parser("compare", help="Gespeicherte Exposés vergleichen")
    p_compare.add_argument("--file", required=True, help="Pfad zur gespeicherten JSON-Datei")
    p_compare.add_argument("--investor-profile", default="", help="Dein Investoren-Profil für Claude")

    return parser


if __name__ == "__main__":
    parser = build_parser()
    args = parser.parse_args()

    dispatch = {"search": cmd_search, "expose": cmd_expose, "compare": cmd_compare}
    dispatch[args.command](args)
