"""Output formatters for vehicle data: CSV, JSON, and console table."""

import csv
import json
import logging
import os
from datetime import datetime

from tabulate import tabulate

from .scraper import Vehicle

logger = logging.getLogger(__name__)


class OutputFormatter:
    """Formats and writes vehicle data to CSV, JSON, and/or console."""

    def __init__(self, output_dir: str = "output"):
        self.output_dir = output_dir

    def output(self, vehicles: list[Vehicle], formats: list[str] | None = None):
        """Output vehicle data in the specified formats.

        Args:
            vehicles: List of Vehicle objects to output.
            formats: List of format strings: 'csv', 'json', 'console'.
                     Defaults to all three.
        """
        if formats is None:
            formats = ["console", "csv", "json"]

        if not vehicles:
            print("\nNo vehicles found matching your criteria.")
            return

        for fmt in formats:
            if fmt == "console":
                self.to_console(vehicles)
            elif fmt == "csv":
                path = self.to_csv(vehicles)
                print(f"\nCSV saved to: {path}")
            elif fmt == "json":
                path = self.to_json(vehicles)
                print(f"JSON saved to: {path}")
            else:
                logger.warning(f"Unknown output format: {fmt}")

    def to_console(self, vehicles: list[Vehicle]):
        """Print vehicles as a formatted table to the console."""
        headers = ["#", "Year", "Make", "Model", "Price", "Mileage", "Color", "URL"]
        rows = []
        for i, v in enumerate(vehicles, 1):
            rows.append([
                i,
                v.year or "N/A",
                v.make or "N/A",
                v.model or "N/A",
                f"${v.price:,}" if v.price else "N/A",
                f"{v.mileage:,} mi" if v.mileage else "N/A",
                v.exterior_color or "N/A",
                v.url or "N/A",
            ])

        print(f"\n{'=' * 80}")
        print(f"  Carvana Vehicle Results: {len(vehicles)} vehicles found")
        print(f"{'=' * 80}\n")
        print(tabulate(rows, headers=headers, tablefmt="grid"))
        print()

    def to_csv(self, vehicles: list[Vehicle]) -> str:
        """Write vehicles to a CSV file. Returns the file path."""
        os.makedirs(self.output_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = os.path.join(self.output_dir, f"carvana_vehicles_{timestamp}.csv")

        fieldnames = [
            "year", "make", "model", "trim", "price", "mileage",
            "exterior_color", "interior_color", "drivetrain", "transmission",
            "engine", "fuel_type", "mpg", "vin", "stock_number", "url",
        ]

        with open(filepath, "w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fieldnames, extrasaction="ignore")
            writer.writeheader()
            for v in vehicles:
                writer.writerow(v.to_dict())

        logger.info(f"Wrote {len(vehicles)} vehicles to {filepath}")
        return filepath

    def to_json(self, vehicles: list[Vehicle]) -> str:
        """Write vehicles to a JSON file. Returns the file path."""
        os.makedirs(self.output_dir, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        filepath = os.path.join(self.output_dir, f"carvana_vehicles_{timestamp}.json")

        data = {
            "scrape_date": datetime.now().isoformat(),
            "total_vehicles": len(vehicles),
            "vehicles": [v.to_dict() for v in vehicles],
        }

        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, ensure_ascii=False)

        logger.info(f"Wrote {len(vehicles)} vehicles to {filepath}")
        return filepath
