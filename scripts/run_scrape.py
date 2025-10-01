#!/usr/bin/env python3
"""CLI script for scraping job postings."""
import argparse
import asyncio
import json
import logging
import os
import sys
from datetime import datetime

from app.scraper.playwright_scraper import scrape_job
from app.scraper.bs_scraper import scrape_job_bs
from app.scraper.utils import setup_logging, check_robots, sleep_between_requests

logger = logging.getLogger(__name__)


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(description="Scrape job posting from iCIMS")
    parser.add_argument(
        "--url", 
        required=True, 
        help="URL of the job posting to scrape"
    )
    parser.add_argument(
        "--out", 
        default=None, 
        help="Output file path (default: output/job_data_YYYYMMDD_HHMMSS.json)"
    )
    parser.add_argument(
        "--headless", 
        action="store_true", 
        default=True,
        help="Run browser in headless mode (default: True)"
    )
    parser.add_argument(
        "--no-headless", 
        action="store_false", 
        dest="headless",
        help="Run browser in non-headless mode"
    )
    parser.add_argument(
        "--timeout", 
        type=int, 
        default=30000, 
        help="Timeout in milliseconds (default: 30000)"
    )
    parser.add_argument(
        "--use-fallback", 
        action="store_true", 
        help="Use BeautifulSoup fallback scraper"
    )
    parser.add_argument(
        "--ignore-robots", 
        action="store_true", 
        help="Ignore robots.txt restrictions"
    )
    parser.add_argument(
        "--sleep-between-requests", 
        type=float, 
        default=1.0, 
        help="Delay between requests in seconds (default: 1.0)"
    )
    parser.add_argument(
        "--log-level", 
        default="INFO", 
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging level (default: INFO)"
    )
    
    args = parser.parse_args()
    
    # Set up logging
    setup_logging(args.log_level)
    
    # Validate URL
    if not args.url:
        logger.error("URL is required")
        sys.exit(1)
    
    # Check robots.txt unless ignored
    if not args.ignore_robots:
        robots_result = check_robots(args.url)
        if robots_result.get("is_disallowed"):
            logger.warning("Scraping disallowed by robots.txt. Use --ignore-robots to override.")
            sys.exit(1)
    
    # Sleep between requests if specified
    if args.sleep_between_requests > 0:
        sleep_between_requests(args.sleep_between_requests)
    
    # Scrape the job
    try:
        if args.use_fallback:
            logger.info("Using BeautifulSoup fallback scraper")
            job_data = scrape_job_bs(args.url, timeout=args.timeout//1000)  # Convert ms to seconds
        else:
            logger.info("Using Playwright scraper")
            job_data = asyncio.run(
                scrape_job(args.url, headless=args.headless, timeout=args.timeout)
            )
        
        # Determine output file path
        if args.out:
            output_file = args.out
        else:
            # Create output directory if it doesn't exist
            output_dir = "output"
            os.makedirs(output_dir, exist_ok=True)
            # Generate filename with timestamp
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_file = os.path.join(output_dir, f"job_data_{timestamp}.json")
        
        # Write job data to JSON file
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(job_data, f, indent=2, ensure_ascii=False)
        
        logger.info(f"Job data saved to {output_file}")
        print(f"Job data saved to {output_file}")
        
    except Exception as e:
        logger.error(f"Error scraping job: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()