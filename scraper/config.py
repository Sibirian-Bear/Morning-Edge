"""
Configuration for ImmobilienScout24 Scraper
"""
import os
from dotenv import load_dotenv

load_dotenv()

# Claude API
ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

# Scraper settings
REQUEST_DELAY_SECONDS = 3          # Pause between requests (be respectful)
MAX_PAGES = 5                      # Max search result pages to fetch
MAX_EXPOSES = 50                   # Max exposés to scrape per run
REQUEST_TIMEOUT = 15               # HTTP timeout in seconds

# IS24 base URL
BASE_URL = "https://www.immobilienscout24.de"

# Default HTTP headers to mimic a browser
HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/122.0.0.0 Safari/537.36"
    ),
    "Accept-Language": "de-DE,de;q=0.9,en;q=0.8",
    "Accept": "text/html,application/xhtml+xml,application/xhtml+xml,*/*;q=0.8",
    "Referer": "https://www.immobilienscout24.de/",
}

# Output directory for scraped data
OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "data")
