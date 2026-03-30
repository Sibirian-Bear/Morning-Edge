"""
ImmobilienScout24 Scraper

Fetches search results and individual exposé pages.
Embeds data from IS24's __NEXT_DATA__ JSON blob and falls back to HTML parsing.

Usage:
    from scraper import IS24Scraper
    scraper = IS24Scraper()
    results = scraper.search(city="Berlin", property_type="wohnung-kaufen", max_price=500000)
"""
import json
import re
import time
import logging
from dataclasses import dataclass, field, asdict
from typing import Optional
from urllib.parse import urlencode, urljoin

import requests
from bs4 import BeautifulSoup

from config import BASE_URL, HEADERS, REQUEST_DELAY_SECONDS, REQUEST_TIMEOUT, MAX_PAGES

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------

@dataclass
class Expose:
    id: str = ""
    url: str = ""
    title: str = ""
    price: Optional[float] = None
    price_currency: str = "EUR"
    living_area_sqm: Optional[float] = None
    plot_area_sqm: Optional[float] = None
    rooms: Optional[float] = None
    address: str = ""
    city: str = ""
    zip_code: str = ""
    property_type: str = ""
    year_built: Optional[int] = None
    floor: Optional[str] = None
    total_floors: Optional[int] = None
    condition: str = ""
    heating_type: str = ""
    energy_certificate: str = ""
    description: str = ""
    equipment_description: str = ""
    location_description: str = ""
    other_costs: Optional[float] = None   # Nebenkosten
    images: list = field(default_factory=list)
    raw: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        d.pop("raw", None)
        return d


# ---------------------------------------------------------------------------
# Scraper
# ---------------------------------------------------------------------------

class IS24Scraper:
    """Scrapes ImmobilienScout24 search results and exposé details."""

    PROPERTY_TYPES = {
        "wohnung-kaufen": "Eigentumswohnung",
        "haus-kaufen": "Haus kaufen",
        "wohnung-mieten": "Wohnung mieten",
        "haus-mieten": "Haus mieten",
        "grundstueck-kaufen": "Grundstück",
        "gewerbe": "Gewerbe",
    }

    def __init__(self):
        self.session = requests.Session()
        self.session.headers.update(HEADERS)

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def search(
        self,
        city: str,
        property_type: str = "wohnung-kaufen",
        max_price: Optional[int] = None,
        min_price: Optional[int] = None,
        min_rooms: Optional[float] = None,
        min_area: Optional[float] = None,
        max_pages: int = MAX_PAGES,
    ) -> list[Expose]:
        """
        Search IS24 and return a list of Expose objects.

        Args:
            city:          City name, e.g. "Berlin", "München", "Hamburg"
            property_type: One of PROPERTY_TYPES keys, default "wohnung-kaufen"
            max_price:     Maximum price in EUR
            min_price:     Minimum price in EUR
            min_rooms:     Minimum number of rooms
            min_area:      Minimum living area in m²
            max_pages:     How many result pages to fetch (default from config)
        """
        listing_urls = self._collect_listing_urls(
            city, property_type, max_price, min_price, min_rooms, min_area, max_pages
        )
        log.info("Fetching %d exposé pages ...", len(listing_urls))

        exposes: list[Expose] = []
        for url in listing_urls:
            try:
                expose = self.fetch_expose(url)
                exposes.append(expose)
                log.info("  ✓ %s — %s", expose.id, expose.title[:60])
            except Exception as exc:
                log.warning("  ✗ Could not parse %s: %s", url, exc)
            time.sleep(REQUEST_DELAY_SECONDS)

        return exposes

    def fetch_expose(self, url: str) -> Expose:
        """Fetch and parse a single exposé URL."""
        html = self._get(url)
        soup = BeautifulSoup(html, "lxml")
        expose = Expose(url=url)

        # 1. Try __NEXT_DATA__ (Next.js SSR JSON) – richest source
        next_data = self._extract_next_data(soup)
        if next_data:
            self._parse_next_data(expose, next_data)

        # 2. Fallback / supplement with HTML parsing
        if not expose.title:
            self._parse_html(expose, soup)

        # Extract ID from URL if not set
        if not expose.id:
            m = re.search(r"/(\d+)/", url)
            if m:
                expose.id = m.group(1)

        return expose

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _collect_listing_urls(
        self,
        city: str,
        property_type: str,
        max_price: Optional[int],
        min_price: Optional[int],
        min_rooms: Optional[float],
        min_area: Optional[float],
        max_pages: int,
    ) -> list[str]:
        urls: list[str] = []
        city_slug = city.lower().replace(" ", "-").replace("ü", "ue").replace("ö", "oe").replace("ä", "ae")

        for page in range(1, max_pages + 1):
            params: dict = {}
            if max_price:
                params["pricemax"] = max_price
            if min_price:
                params["pricemin"] = min_price
            if min_rooms:
                params["numberofrooms"] = min_rooms
            if min_area:
                params["livingspace"] = min_area
            if page > 1:
                params["pagenumber"] = page

            search_url = f"{BASE_URL}/Suche/de/{city_slug}/{property_type}"
            if params:
                search_url += "?" + urlencode(params)

            log.info("Fetching search page %d: %s", page, search_url)
            try:
                html = self._get(search_url)
            except Exception as exc:
                log.warning("Failed to fetch search page %d: %s", page, exc)
                break

            page_urls = self._extract_listing_urls(html)
            if not page_urls:
                log.info("No more listings found on page %d — stopping.", page)
                break

            urls.extend(page_urls)
            log.info("  Found %d listings (total so far: %d)", len(page_urls), len(urls))
            time.sleep(REQUEST_DELAY_SECONDS)

        # Deduplicate preserving order
        seen: set[str] = set()
        unique: list[str] = []
        for u in urls:
            if u not in seen:
                seen.add(u)
                unique.append(u)
        return unique

    def _extract_listing_urls(self, html: str) -> list[str]:
        """Extract individual exposé URLs from a search results page."""
        soup = BeautifulSoup(html, "lxml")
        urls: list[str] = []

        # IS24 embeds results in __NEXT_DATA__ on search pages too
        next_data = self._extract_next_data(soup)
        if next_data:
            urls = self._extract_urls_from_next_data(next_data)
            if urls:
                return urls

        # Fallback: look for anchor tags with /expose/ in href
        for a in soup.find_all("a", href=re.compile(r"/expose/\d+")):
            href = a["href"]
            full = href if href.startswith("http") else urljoin(BASE_URL, href)
            urls.append(full)

        return list(dict.fromkeys(urls))  # deduplicate

    def _extract_urls_from_next_data(self, data: dict) -> list[str]:
        """Navigate __NEXT_DATA__ structure to find listing URLs."""
        urls: list[str] = []
        try:
            # Path varies across IS24 versions — try common paths
            props = data.get("props", {})
            page_props = props.get("pageProps", {})

            # Try searchResponseModel
            srm = (
                page_props.get("searchResponseModel")
                or page_props.get("hydrationData", {}).get("searchResponseModel")
                or {}
            )
            results = (
                srm.get("resultlist.resultlist", {})
                .get("resultlistEntries", [{}])[0]
                .get("resultlistEntry", [])
            )
            for entry in results:
                expose_id = (
                    entry.get("resultlist.realEstate", {}).get("@id")
                    or entry.get("@id")
                )
                if expose_id:
                    urls.append(f"{BASE_URL}/expose/{expose_id}")
        except (KeyError, IndexError, TypeError):
            pass
        return urls

    def _extract_next_data(self, soup: BeautifulSoup) -> Optional[dict]:
        """Extract and parse the __NEXT_DATA__ JSON from a page."""
        tag = soup.find("script", id="__NEXT_DATA__")
        if tag and tag.string:
            try:
                return json.loads(tag.string)
            except json.JSONDecodeError:
                pass

        # Some IS24 pages use a different script tag
        for script in soup.find_all("script", type="application/json"):
            try:
                data = json.loads(script.string or "")
                if "props" in data or "resultlist" in str(data)[:200]:
                    return data
            except (json.JSONDecodeError, TypeError):
                pass
        return None

    def _parse_next_data(self, expose: Expose, data: dict) -> None:
        """Extract expose fields from __NEXT_DATA__."""
        try:
            props = data.get("props", {})
            page_props = props.get("pageProps", {})

            # IS24 stores the expose under different keys depending on version
            re_data = (
                page_props.get("expose", {}).get("realEstate")
                or page_props.get("realEstate")
                or page_props.get("hydrationData", {}).get("expose", {}).get("realEstate")
                or {}
            )

            expose.id = str(re_data.get("@id", expose.id))
            expose.title = re_data.get("title", "")
            expose.property_type = re_data.get("type", "")
            expose.address = self._build_address(re_data.get("address", {}))
            expose.city = re_data.get("address", {}).get("city", "")
            expose.zip_code = re_data.get("address", {}).get("postcode", "")

            # Price
            price_info = re_data.get("price", {})
            expose.price = price_info.get("value")
            expose.price_currency = price_info.get("currency", "EUR")

            # Living area
            expose.living_area_sqm = re_data.get("livingSpace")
            expose.plot_area_sqm = re_data.get("plotArea")
            expose.rooms = re_data.get("numberOfRooms")
            expose.year_built = re_data.get("constructionYear")
            expose.condition = re_data.get("condition", "")
            expose.heating_type = re_data.get("heatingType", "")
            expose.floor = str(re_data.get("floor", "")) if re_data.get("floor") is not None else ""
            expose.total_floors = re_data.get("numberOfFloors")

            # Descriptions
            expose.description = re_data.get("descriptionNote", "")
            expose.equipment_description = re_data.get("furnishingNote", "")
            expose.location_description = re_data.get("locationNote", "")

            # Energy certificate
            ec = re_data.get("energyPerformanceCertificate", {})
            if isinstance(ec, dict):
                expose.energy_certificate = ec.get("energyEfficiencyClass", "")

            # Images
            expose.images = [
                img.get("@href", "")
                for img in re_data.get("galleryAttachments", {}).get("attachment", [])
                if img.get("@href")
            ]

            expose.raw = re_data

        except (KeyError, TypeError) as exc:
            log.debug("__NEXT_DATA__ parsing incomplete: %s", exc)

    def _parse_html(self, expose: Expose, soup: BeautifulSoup) -> None:
        """Fallback HTML parser for exposé pages."""
        # Title
        h1 = soup.find("h1")
        if h1:
            expose.title = h1.get_text(strip=True)

        # Price — common patterns
        for selector in [
            "[data-testid='price-value']",
            ".is24-value.is24qa-kaufpreis",
            "#price-value",
        ]:
            el = soup.select_one(selector)
            if el:
                text = el.get_text(strip=True).replace(".", "").replace(",", ".").replace("€", "").strip()
                try:
                    expose.price = float(re.search(r"[\d.]+", text).group())
                except (ValueError, AttributeError):
                    pass
                break

        # Key facts table
        for row in soup.select(".criteriagroup .criteria-api-data-block, .result-list-entry__criteria"):
            label = row.select_one(".criteriagroup__key, .key")
            value = row.select_one(".criteriagroup__value, .value")
            if label and value:
                k = label.get_text(strip=True).lower()
                v = value.get_text(strip=True)
                if "wohnfläche" in k or "fläche" in k:
                    m = re.search(r"[\d,]+", v.replace(".", ""))
                    if m:
                        expose.living_area_sqm = float(m.group().replace(",", "."))
                elif "zimmer" in k:
                    m = re.search(r"[\d,]+", v)
                    if m:
                        expose.rooms = float(m.group().replace(",", "."))

        # Address
        addr = soup.select_one(".address-block, [data-testid='expose-address']")
        if addr:
            expose.address = addr.get_text(separator=" ", strip=True)

        # Description texts
        for key, selector in [
            ("description", "#is24-content .object-description"),
            ("equipment_description", "#is24-content .object-furnishings"),
            ("location_description", "#is24-content .object-location"),
        ]:
            el = soup.select_one(selector)
            if el:
                setattr(expose, key, el.get_text(separator="\n", strip=True))

    @staticmethod
    def _build_address(addr: dict) -> str:
        parts = [
            addr.get("street", ""),
            addr.get("houseNumber", ""),
            addr.get("postcode", ""),
            addr.get("city", ""),
        ]
        return " ".join(p for p in parts if p).strip()

    def _get(self, url: str) -> str:
        response = self.session.get(url, timeout=REQUEST_TIMEOUT)
        response.raise_for_status()
        return response.text
