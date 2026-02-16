"""Core scraper for Carvana vehicle listings."""

import base64
import json
import logging
import re
import time
from dataclasses import dataclass, field, asdict
from typing import Optional

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


@dataclass
class Vehicle:
    """Represents a vehicle listing from Carvana."""
    year: Optional[int] = None
    make: Optional[str] = None
    model: Optional[str] = None
    trim: Optional[str] = None
    price: Optional[int] = None
    mileage: Optional[int] = None
    exterior_color: Optional[str] = None
    interior_color: Optional[str] = None
    drivetrain: Optional[str] = None
    transmission: Optional[str] = None
    engine: Optional[str] = None
    fuel_type: Optional[str] = None
    mpg: Optional[str] = None
    vin: Optional[str] = None
    stock_number: Optional[str] = None
    url: Optional[str] = None
    image_url: Optional[str] = None

    def to_dict(self) -> dict:
        return asdict(self)

    @property
    def title(self) -> str:
        parts = [str(self.year) if self.year else "", self.make or "", self.model or ""]
        return " ".join(p for p in parts if p).strip()


def _build_search_url(
    min_price: Optional[int] = None,
    max_price: Optional[int] = None,
    min_mileage: Optional[int] = None,
    max_mileage: Optional[int] = None,
    page: int = 1,
) -> str:
    """Build a Carvana search URL with encoded filters."""
    filters = {}
    if min_price is not None or max_price is not None:
        price_filter = {}
        if min_price is not None:
            price_filter["min"] = min_price
        if max_price is not None:
            price_filter["max"] = max_price
        filters["price"] = price_filter

    if min_mileage is not None or max_mileage is not None:
        mileage_filter = {}
        if min_mileage is not None:
            mileage_filter["min"] = min_mileage
        if max_mileage is not None:
            mileage_filter["max"] = max_mileage
        filters["mileage"] = mileage_filter

    if filters:
        payload = {"filters": filters, "page": page}
        encoded = base64.b64encode(json.dumps(payload).encode()).decode()
        return f"https://www.carvana.com/cars/filters?cvnaid={encoded}"

    if page > 1:
        return f"https://www.carvana.com/cars?page={page}"
    return "https://www.carvana.com/cars"


class CarvanaScraper:
    """Scrapes vehicle listings from Carvana.com.

    Uses Selenium with undetected-chromedriver to bypass bot detection
    and render JavaScript-heavy pages.
    """

    BASE_URL = "https://www.carvana.com"

    def __init__(
        self,
        headless: bool = True,
        page_load_timeout: int = 30,
        delay_between_pages: float = 3.0,
    ):
        self.headless = headless
        self.page_load_timeout = page_load_timeout
        self.delay_between_pages = delay_between_pages
        self._driver = None

    def _init_driver(self):
        """Initialize undetected Chrome driver."""
        try:
            import undetected_chromedriver as uc

            options = uc.ChromeOptions()
            if self.headless:
                options.add_argument("--headless=new")
            options.add_argument("--no-sandbox")
            options.add_argument("--disable-dev-shm-usage")
            options.add_argument("--disable-gpu")
            options.add_argument("--window-size=1920,1080")
            options.add_argument(
                "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
            )

            self._driver = uc.Chrome(options=options)
            self._driver.set_page_load_timeout(self.page_load_timeout)
            logger.info("Initialized undetected Chrome driver")
        except ImportError:
            logger.warning(
                "undetected-chromedriver not available, falling back to standard Selenium"
            )
            self._init_standard_driver()
        except Exception as e:
            logger.warning(f"Failed to init undetected driver: {e}, trying standard Selenium")
            self._init_standard_driver()

    def _init_standard_driver(self):
        """Fallback to standard Selenium Chrome driver."""
        from selenium import webdriver
        from selenium.webdriver.chrome.options import Options
        from selenium.webdriver.chrome.service import Service
        from webdriver_manager.chrome import ChromeDriverManager

        options = Options()
        if self.headless:
            options.add_argument("--headless=new")
        options.add_argument("--no-sandbox")
        options.add_argument("--disable-dev-shm-usage")
        options.add_argument("--disable-gpu")
        options.add_argument("--window-size=1920,1080")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument(
            "--user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        )
        options.add_experimental_option("excludeSwitches", ["enable-automation"])

        service = Service(ChromeDriverManager().install())
        self._driver = webdriver.Chrome(service=service, options=options)
        self._driver.set_page_load_timeout(self.page_load_timeout)
        logger.info("Initialized standard Chrome driver")

    def _close_driver(self):
        """Close the browser driver."""
        if self._driver:
            try:
                self._driver.quit()
            except Exception:
                pass
            self._driver = None

    def scrape(
        self,
        max_pages: int = 10,
        min_price: Optional[int] = None,
        max_price: Optional[int] = None,
        min_mileage: Optional[int] = None,
        max_mileage: Optional[int] = None,
    ) -> list[Vehicle]:
        """Scrape vehicle listings from Carvana.

        Args:
            max_pages: Maximum number of result pages to scrape.
            min_price: Pre-filter minimum price (applied at URL level).
            max_price: Pre-filter maximum price (applied at URL level).
            min_mileage: Pre-filter minimum mileage (applied at URL level).
            max_mileage: Pre-filter maximum mileage (applied at URL level).

        Returns:
            List of Vehicle objects.
        """
        all_vehicles = []
        self._init_driver()

        try:
            for page in range(1, max_pages + 1):
                url = _build_search_url(
                    min_price=min_price,
                    max_price=max_price,
                    min_mileage=min_mileage,
                    max_mileage=max_mileage,
                    page=page,
                )
                logger.info(f"Scraping page {page}: {url}")

                vehicles = self._scrape_page(url)
                if not vehicles:
                    logger.info(f"No vehicles found on page {page}, stopping pagination")
                    break

                all_vehicles.extend(vehicles)
                logger.info(f"Found {len(vehicles)} vehicles on page {page} "
                            f"(total: {len(all_vehicles)})")

                if page < max_pages:
                    time.sleep(self.delay_between_pages)
        finally:
            self._close_driver()

        return all_vehicles

    def _scrape_page(self, url: str) -> list[Vehicle]:
        """Scrape a single page of vehicle listings."""
        from selenium.webdriver.common.by import By
        from selenium.webdriver.support.ui import WebDriverWait
        from selenium.webdriver.support import expected_conditions as EC

        try:
            self._driver.get(url)
        except Exception as e:
            logger.error(f"Failed to load page: {e}")
            return []

        # Wait for vehicle cards to load
        try:
            WebDriverWait(self._driver, 15).until(
                EC.presence_of_element_located((By.CSS_SELECTOR, self._vehicle_card_selector()))
            )
        except Exception:
            logger.warning("Timed out waiting for vehicle cards to appear")

        # Scroll down to trigger lazy loading
        self._scroll_page()

        # Parse the page source with BeautifulSoup
        soup = BeautifulSoup(self._driver.page_source, "html.parser")
        return self._parse_vehicle_cards(soup)

    def _vehicle_card_selector(self) -> str:
        """CSS selector for vehicle result cards.

        Carvana uses various class names and data attributes. We try multiple
        selectors and use the first one that matches.
        """
        return (
            "[data-qa='result-tile'], "
            "[class*='result-tile'], "
            "[class*='vehicle-card'], "
            "[class*='inventory-tile'], "
            "article[class*='car']"
        )

    def _scroll_page(self):
        """Scroll the page to trigger lazy-loaded content."""
        try:
            last_height = self._driver.execute_script("return document.body.scrollHeight")
            for _ in range(3):
                self._driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
                time.sleep(1.5)
                new_height = self._driver.execute_script("return document.body.scrollHeight")
                if new_height == last_height:
                    break
                last_height = new_height
        except Exception as e:
            logger.debug(f"Scroll error (non-fatal): {e}")

    def _parse_vehicle_cards(self, soup: BeautifulSoup) -> list[Vehicle]:
        """Parse vehicle cards from page HTML."""
        vehicles = []

        # Try multiple selector strategies
        cards = (
            soup.select("[data-qa='result-tile']")
            or soup.select("[class*='result-tile']")
            or soup.select("[class*='vehicle-card']")
            or soup.select("[class*='inventory-tile']")
            or soup.select("article[class*='car']")
        )

        if not cards:
            # Fallback: look for structured data (JSON-LD)
            vehicles = self._parse_json_ld(soup)
            if vehicles:
                return vehicles

            # Try parsing from Next.js data or inline scripts
            vehicles = self._parse_inline_data(soup)
            if vehicles:
                return vehicles

            logger.warning("Could not find vehicle cards with any known selector")
            return []

        for card in cards:
            vehicle = self._parse_single_card(card)
            if vehicle and (vehicle.price is not None or vehicle.make):
                vehicles.append(vehicle)

        return vehicles

    def _parse_single_card(self, card) -> Optional[Vehicle]:
        """Parse a single vehicle card element."""
        vehicle = Vehicle()

        # Extract title/name (year, make, model)
        title_el = (
            card.select_one("[data-qa='make-model']")
            or card.select_one("[class*='make-model']")
            or card.select_one("[class*='vehicle-title']")
            or card.select_one("h2")
            or card.select_one("h3")
        )
        if title_el:
            self._parse_title(title_el.get_text(strip=True), vehicle)

        # Extract trim
        trim_el = (
            card.select_one("[data-qa='trim']")
            or card.select_one("[class*='trim']")
        )
        if trim_el:
            vehicle.trim = trim_el.get_text(strip=True)

        # Extract price
        price_el = (
            card.select_one("[data-qa='price']")
            or card.select_one("[class*='price']")
            or card.select_one("[data-qa='result-tile-price']")
        )
        if price_el:
            vehicle.price = self._parse_number(price_el.get_text(strip=True))

        # Extract mileage
        mileage_el = (
            card.select_one("[data-qa='mileage']")
            or card.select_one("[class*='mileage']")
            or card.select_one("[data-qa='vehicle-mileage']")
        )
        if mileage_el:
            vehicle.mileage = self._parse_number(mileage_el.get_text(strip=True))

        # Extract exterior color
        color_el = (
            card.select_one("[data-qa='exterior-color']")
            or card.select_one("[class*='exterior-color']")
        )
        if color_el:
            vehicle.exterior_color = color_el.get_text(strip=True)

        # Extract link
        link_el = card.select_one("a[href*='/vehicle/']") or card.select_one("a[href]")
        if link_el and link_el.get("href"):
            href = link_el["href"]
            vehicle.url = href if href.startswith("http") else f"{self.BASE_URL}{href}"

        # Extract image
        img_el = card.select_one("img[src]")
        if img_el:
            vehicle.image_url = img_el.get("src", "")

        return vehicle

    def _parse_title(self, title: str, vehicle: Vehicle):
        """Parse year, make, and model from a title string like '2021 Toyota Camry'."""
        # Match pattern: optional year + make + model (+ trim)
        match = re.match(r"(\d{4})\s+(\S+)\s+(.*)", title)
        if match:
            vehicle.year = int(match.group(1))
            vehicle.make = match.group(2)
            vehicle.model = match.group(3).strip()
        else:
            # No year found, try make + model
            parts = title.split(None, 1)
            if len(parts) >= 2:
                vehicle.make = parts[0]
                vehicle.model = parts[1]
            elif parts:
                vehicle.make = parts[0]

    def _parse_json_ld(self, soup: BeautifulSoup) -> list[Vehicle]:
        """Parse vehicles from JSON-LD structured data."""
        vehicles = []
        for script in soup.select('script[type="application/ld+json"]'):
            try:
                data = json.loads(script.string)
                items = data if isinstance(data, list) else [data]
                for item in items:
                    if item.get("@type") in ("Car", "Vehicle", "Product"):
                        vehicle = Vehicle()
                        vehicle.make = item.get("brand", {}).get("name", "") if isinstance(item.get("brand"), dict) else item.get("brand", "")
                        vehicle.model = item.get("model", "")
                        vehicle.year = self._safe_int(item.get("vehicleModelDate") or item.get("productionDate"))
                        vehicle.mileage = self._parse_number(
                            str(item.get("mileageFromOdometer", {}).get("value", ""))
                            if isinstance(item.get("mileageFromOdometer"), dict)
                            else str(item.get("mileageFromOdometer", ""))
                        )
                        offers = item.get("offers", {})
                        if isinstance(offers, dict):
                            vehicle.price = self._parse_number(str(offers.get("price", "")))
                        vehicle.url = item.get("url", "")
                        vehicle.vin = item.get("vehicleIdentificationNumber", "")
                        vehicle.exterior_color = item.get("color", "")
                        if vehicle.make or vehicle.price:
                            vehicles.append(vehicle)
            except (json.JSONDecodeError, TypeError):
                continue
        return vehicles

    def _parse_inline_data(self, soup: BeautifulSoup) -> list[Vehicle]:
        """Parse vehicles from inline JavaScript data (e.g., Next.js __NEXT_DATA__)."""
        vehicles = []
        for script in soup.select("script"):
            text = script.string or ""
            if "__NEXT_DATA__" in text or "inventory" in text.lower():
                # Try to extract JSON from script content
                json_match = re.search(r'\{.*"inventory".*\}', text, re.DOTALL)
                if not json_match:
                    json_match = re.search(r'__NEXT_DATA__\s*=\s*(\{.*?\})\s*;', text, re.DOTALL)
                if json_match:
                    try:
                        data = json.loads(json_match.group(0) if "inventory" in (json_match.group(0)[:100].lower()) else json_match.group(1))
                        vehicles = self._extract_from_nested(data)
                    except (json.JSONDecodeError, IndexError, TypeError):
                        continue
        return vehicles

    def _extract_from_nested(self, data, depth=0) -> list[Vehicle]:
        """Recursively search for vehicle data in nested JSON structures."""
        if depth > 10:
            return []

        vehicles = []

        if isinstance(data, dict):
            # Check if this dict looks like a vehicle
            if any(k in data for k in ("make", "model", "price", "mileage", "vin")):
                vehicle = Vehicle()
                vehicle.make = data.get("make", "")
                vehicle.model = data.get("model", "")
                vehicle.year = self._safe_int(data.get("year"))
                vehicle.price = self._parse_number(str(data.get("price", "")))
                vehicle.mileage = self._parse_number(str(data.get("mileage", "")))
                vehicle.trim = data.get("trim", "")
                vehicle.vin = data.get("vin", "")
                vehicle.exterior_color = data.get("exteriorColor") or data.get("color", "")
                vehicle.url = data.get("url", "")
                if vehicle.make or vehicle.price:
                    vehicles.append(vehicle)

            # Recurse into values
            for value in data.values():
                vehicles.extend(self._extract_from_nested(value, depth + 1))

        elif isinstance(data, list):
            for item in data:
                vehicles.extend(self._extract_from_nested(item, depth + 1))

        return vehicles

    @staticmethod
    def _parse_number(text: str) -> Optional[int]:
        """Extract a numeric value from text like '$24,500' or '45,230 mi'."""
        if not text:
            return None
        digits = re.sub(r"[^\d]", "", text)
        return int(digits) if digits else None

    @staticmethod
    def _safe_int(value) -> Optional[int]:
        """Safely convert a value to int."""
        if value is None:
            return None
        try:
            return int(value)
        except (ValueError, TypeError):
            return None
