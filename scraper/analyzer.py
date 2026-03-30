"""
Claude-powered analysis of ImmobilienScout24 exposés.

Provides two analysis modes:
  1. Single expose deep-dive  → investment potential, risks, price/m² benchmark
  2. Portfolio comparison     → ranking of multiple exposés by investment criteria
"""
import json
import logging
from typing import Optional

import anthropic

from config import ANTHROPIC_API_KEY
from scraper import Expose

log = logging.getLogger(__name__)

MODEL = "claude-sonnet-4-6"

SINGLE_EXPOSE_SYSTEM = """Du bist ein erfahrener Immobilieninvestor und Gutachter in Deutschland.
Analysiere das folgende Immobilien-Exposé aus Immobilienscout24 sachlich und präzise.

Deine Analyse enthält immer:
1. **Zusammenfassung** – Was ist das Objekt, wo liegt es, was kostet es?
2. **Preis-Einschätzung** – Preis/m² im Vergleich zum Markt (nutze dein Wissen über typische Preise)
3. **Renditepotenzial** – Kauf zur Eigennutzung oder Vermietung? Ggf. Mietrendite-Schätzung
4. **Stärken** (Bullet Points)
5. **Risiken & Schwachstellen** (Bullet Points)
6. **Empfehlung** – Kaufen / Prüfen / Meiden mit Begründung

Antworte auf Deutsch. Sei ehrlich, auch wenn das Objekt schlechte Kennzahlen hat."""

PORTFOLIO_SYSTEM = """Du bist ein erfahrener Immobilieninvestor in Deutschland.
Du erhältst mehrere Immobilien-Exposés und sollst sie für einen Investor vergleichen und ranken.

Deine Analyse enthält:
1. **Ranking** – Nummerierte Liste der Objekte vom besten zum schlechtesten Investment
2. **Vergleichstabelle** – Preis, m², Preis/m², Zimmer, Lage für jedes Objekt
3. **Top-Empfehlung** – Welches Objekt und warum
4. **Ausschlusskriterien** – Welche Objekte du direkt ausschließt und warum

Antworte auf Deutsch. Sei konkret und zahlenbasiert."""


class IS24Analyzer:
    """Uses Claude to analyze scraped exposé data."""

    def __init__(self, api_key: str = ANTHROPIC_API_KEY):
        if not api_key:
            raise ValueError(
                "ANTHROPIC_API_KEY nicht gesetzt. "
                "Bitte in .env Datei oder Umgebungsvariable setzen."
            )
        self.client = anthropic.Anthropic(api_key=api_key)

    def analyze_single(
        self,
        expose: Expose,
        extra_context: str = "",
    ) -> str:
        """
        Deep-dive analysis of a single exposé.

        Args:
            expose:        The Expose object to analyze
            extra_context: Optional additional investor context
                           e.g. "Ich suche eine Kapitalanlage mit >4% Bruttorendite"
        """
        prompt = self._format_single_expose(expose)
        if extra_context:
            prompt += f"\n\n**Investoren-Kontext:** {extra_context}"

        log.info("Analysiere Exposé %s mit Claude ...", expose.id)
        message = self.client.messages.create(
            model=MODEL,
            max_tokens=2048,
            system=SINGLE_EXPOSE_SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        )
        return message.content[0].text

    def analyze_portfolio(
        self,
        exposes: list[Expose],
        investor_profile: str = "",
    ) -> str:
        """
        Compare and rank multiple exposés.

        Args:
            exposes:          List of Expose objects
            investor_profile: Optional investor profile
                              e.g. "Kapitalanleger, Budget 500k€, bevorzugt München"
        """
        if not exposes:
            return "Keine Exposés zur Analyse übergeben."

        prompt = f"Ich habe {len(exposes)} Immobilien zur Auswahl:\n\n"
        for i, expose in enumerate(exposes, 1):
            prompt += f"## Objekt {i}\n"
            prompt += self._format_single_expose(expose)
            prompt += "\n\n---\n\n"

        if investor_profile:
            prompt += f"\n**Mein Investoren-Profil:** {investor_profile}"

        log.info("Vergleiche %d Exposés mit Claude ...", len(exposes))
        message = self.client.messages.create(
            model=MODEL,
            max_tokens=4096,
            system=PORTFOLIO_SYSTEM,
            messages=[{"role": "user", "content": prompt}],
        )
        return message.content[0].text

    def extract_key_metrics(self, expose: Expose) -> dict:
        """
        Ask Claude to extract structured key metrics as JSON.
        Useful for building a database or spreadsheet.
        """
        prompt = f"""Extrahiere die wichtigsten Kennzahlen aus diesem Exposé als JSON.

{self._format_single_expose(expose)}

Antworte NUR mit einem JSON-Objekt mit diesen Feldern:
{{
  "preis_eur": <Zahl oder null>,
  "wohnflaeche_qm": <Zahl oder null>,
  "preis_pro_qm": <Zahl oder null>,
  "zimmer": <Zahl oder null>,
  "baujahr": <Zahl oder null>,
  "stadt": "<string>",
  "lage_qualitaet": "<sehr gut|gut|mittel|schlecht|unbekannt>",
  "zustand": "<neuwertig|gut|renovierungsbedarf|sanierungsbedarf|unbekannt>",
  "bruttorendite_schaetzung_prozent": <Zahl oder null>,
  "empfehlung": "<kaufen|prüfen|meiden>"
}}"""

        message = self.client.messages.create(
            model=MODEL,
            max_tokens=512,
            messages=[{"role": "user", "content": prompt}],
        )
        raw = message.content[0].text.strip()
        # Strip markdown code fences if present
        raw = raw.removeprefix("```json").removeprefix("```").removesuffix("```").strip()
        try:
            return json.loads(raw)
        except json.JSONDecodeError:
            log.warning("Claude returned non-JSON for key metrics: %s", raw[:200])
            return {"raw_response": raw}

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    @staticmethod
    def _format_single_expose(expose: Expose) -> str:
        """Format an Expose as a readable text block for Claude."""
        lines = [
            f"**Titel:** {expose.title or 'n/a'}",
            f"**ID:** {expose.id}",
            f"**URL:** {expose.url}",
            f"**Adresse:** {expose.address or 'n/a'}",
            f"**Stadt:** {expose.city or 'n/a'}",
            f"**PLZ:** {expose.zip_code or 'n/a'}",
            f"**Immobilientyp:** {expose.property_type or 'n/a'}",
        ]

        if expose.price is not None:
            lines.append(f"**Kaufpreis:** {expose.price:,.0f} {expose.price_currency}")
        if expose.living_area_sqm is not None:
            lines.append(f"**Wohnfläche:** {expose.living_area_sqm} m²")
            if expose.price:
                ppm2 = expose.price / expose.living_area_sqm
                lines.append(f"**Preis/m²:** {ppm2:,.0f} €/m²")
        if expose.plot_area_sqm:
            lines.append(f"**Grundstücksfläche:** {expose.plot_area_sqm} m²")
        if expose.rooms:
            lines.append(f"**Zimmer:** {expose.rooms}")
        if expose.year_built:
            lines.append(f"**Baujahr:** {expose.year_built}")
        if expose.floor:
            floors = f"{expose.floor}"
            if expose.total_floors:
                floors += f" von {expose.total_floors}"
            lines.append(f"**Etage:** {floors}")
        if expose.condition:
            lines.append(f"**Zustand:** {expose.condition}")
        if expose.heating_type:
            lines.append(f"**Heizung:** {expose.heating_type}")
        if expose.energy_certificate:
            lines.append(f"**Energieeffizienzklasse:** {expose.energy_certificate}")
        if expose.other_costs:
            lines.append(f"**Nebenkosten:** {expose.other_costs:,.0f} €/Monat")

        if expose.description:
            lines.append(f"\n**Objektbeschreibung:**\n{expose.description[:1500]}")
        if expose.equipment_description:
            lines.append(f"\n**Ausstattung:**\n{expose.equipment_description[:800]}")
        if expose.location_description:
            lines.append(f"\n**Lage:**\n{expose.location_description[:800]}")

        return "\n".join(lines)
