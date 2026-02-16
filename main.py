#!/usr/bin/env python3
"""Carvana Vehicle Scraper - CLI entry point.

Scrapes vehicle listings from carvana.com with price and mileage filtering.
Outputs results to console, CSV, and/or JSON.

Usage:
    python main.py
    python main.py --max-price 25000 --max-mileage 50000
    python main.py --config config.json --output csv
    python main.py --min-price 15000 --max-price 30000 --max-mileage 60000 --max-pages 5
"""

import argparse
import json
import logging
import sys

from carvana_scraper import CarvanaScraper, VehicleFilter, OutputFormatter


def load_config(path: str) -> dict:
    """Load configuration from a JSON file."""
    try:
        with open(path, "r") as f:
            return json.load(f)
    except FileNotFoundError:
        return {}
    except json.JSONDecodeError as e:
        print(f"Warning: Invalid config file {path}: {e}")
        return {}


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Scrape Carvana vehicle listings with price and mileage filters.",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  %(prog)s --max-price 25000 --max-mileage 50000
  %(prog)s --min-price 10000 --max-price 35000 --output all
  %(prog)s --config config.json --max-pages 20
        """,
    )

    # Filter options
    filter_group = parser.add_argument_group("Filters")
    filter_group.add_argument("--min-price", type=int, default=None,
                              help="Minimum vehicle price (e.g., 10000)")
    filter_group.add_argument("--max-price", type=int, default=None,
                              help="Maximum vehicle price (e.g., 30000)")
    filter_group.add_argument("--min-mileage", type=int, default=None,
                              help="Minimum mileage (e.g., 0)")
    filter_group.add_argument("--max-mileage", type=int, default=None,
                              help="Maximum mileage (e.g., 50000)")

    # Scraper options
    scraper_group = parser.add_argument_group("Scraper")
    scraper_group.add_argument("--max-pages", type=int, default=None,
                               help="Maximum pages to scrape (default: 10)")
    scraper_group.add_argument("--no-headless", action="store_true",
                               help="Run browser in visible mode (not headless)")
    scraper_group.add_argument("--delay", type=float, default=None,
                               help="Delay between pages in seconds (default: 3)")
    scraper_group.add_argument("--timeout", type=int, default=None,
                               help="Page load timeout in seconds (default: 30)")

    # Output options
    output_group = parser.add_argument_group("Output")
    output_group.add_argument("--output", choices=["csv", "json", "console", "all"],
                              default=None, help="Output format (default: all)")
    output_group.add_argument("--output-dir", default=None,
                              help="Directory for output files (default: output)")

    # Config
    parser.add_argument("--config", default="config.json",
                        help="Path to config file (default: config.json)")
    parser.add_argument("-v", "--verbose", action="store_true",
                        help="Enable verbose logging")

    return parser.parse_args()


def main():
    args = parse_args()

    # Setup logging
    log_level = logging.DEBUG if args.verbose else logging.INFO
    logging.basicConfig(
        level=log_level,
        format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%H:%M:%S",
    )

    # Load config file, then override with CLI args
    config = load_config(args.config)
    filters_cfg = config.get("filters", {})
    scraper_cfg = config.get("scraper", {})
    output_cfg = config.get("output", {})

    # Resolve filter values (CLI args take priority)
    min_price = args.min_price if args.min_price is not None else filters_cfg.get("min_price")
    max_price = args.max_price if args.max_price is not None else filters_cfg.get("max_price")
    min_mileage = args.min_mileage if args.min_mileage is not None else filters_cfg.get("min_mileage")
    max_mileage = args.max_mileage if args.max_mileage is not None else filters_cfg.get("max_mileage")

    # Resolve scraper settings
    max_pages = args.max_pages if args.max_pages is not None else scraper_cfg.get("max_pages", 10)
    headless = not args.no_headless if not args.no_headless else False
    if headless and "headless" in scraper_cfg:
        headless = scraper_cfg["headless"]
    delay = args.delay if args.delay is not None else scraper_cfg.get("delay_between_pages", 3.0)
    timeout = args.timeout if args.timeout is not None else scraper_cfg.get("page_load_timeout", 30)

    # Resolve output settings
    if args.output == "all" or args.output is None:
        output_formats = output_cfg.get("formats", ["console", "csv", "json"])
    else:
        output_formats = [args.output]
    output_dir = args.output_dir or output_cfg.get("directory", "output")

    # Build filter description
    vehicle_filter = VehicleFilter(
        min_price=min_price,
        max_price=max_price,
        min_mileage=min_mileage,
        max_mileage=max_mileage,
    )

    print(f"\nCarvana Vehicle Scraper")
    print(f"  Filters: {vehicle_filter.describe()}")
    print(f"  Max pages: {max_pages}")
    print(f"  Output: {', '.join(output_formats)}")
    print()

    # Run scraper
    scraper = CarvanaScraper(
        headless=headless,
        page_load_timeout=timeout,
        delay_between_pages=delay,
    )

    try:
        vehicles = scraper.scrape(
            max_pages=max_pages,
            min_price=min_price,
            max_price=max_price,
            min_mileage=min_mileage,
            max_mileage=max_mileage,
        )
    except KeyboardInterrupt:
        print("\nScraping interrupted by user.")
        sys.exit(1)
    except Exception as e:
        logging.error(f"Scraping failed: {e}")
        sys.exit(1)

    # Apply local filters (double-check against what the page returned)
    filtered = vehicle_filter.apply(vehicles)

    # Output results
    formatter = OutputFormatter(output_dir=output_dir)
    formatter.output(filtered, formats=output_formats)

    print(f"Done. {len(filtered)} vehicles matched your criteria.")


if __name__ == "__main__":
    main()
