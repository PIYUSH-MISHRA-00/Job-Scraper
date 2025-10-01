"""Playwright-based scraper for job postings."""
import asyncio
import logging
import re
from datetime import datetime
from typing import Dict, Optional
from urllib.parse import urljoin, urlparse

from playwright.async_api import async_playwright

logger = logging.getLogger(__name__)


async def scrape_job(
    url: str, headless: bool = True, timeout: int = 30000, save_debug_html: bool = False
) -> Dict:
    """
    Scrape job details from an iCIMS job posting using Playwright.
    
    Args:
        url: The URL of the job posting
        headless: Whether to run browser in headless mode
        timeout: Timeout in milliseconds for page loading
        save_debug_html: Whether to save HTML for debugging
        
    Returns:
        Dictionary containing job details
    """
    logger.info(f"Scraping job from {url}")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=headless)
        page = await browser.new_page()
        
        # Set a user agent to mimic a real browser
        await page.set_extra_http_headers({
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        })
        
        try:
            # Navigate to the page
            await page.goto(url, timeout=timeout)
            
            # Wait for the iframe to load
            await page.wait_for_selector("#icims_content_iframe", timeout=timeout)
            
            # Get the iframe element
            iframe_element = page.frame_locator("#icims_content_iframe")
            
            # Wait for content inside the iframe
            await iframe_element.locator("h1, .iCIMS_JobContent, div.icims-job-content").first.wait_for(timeout=timeout)
            
            # Additional wait to ensure all content is loaded
            await page.wait_for_timeout(2000)
            
            # Save debug HTML only if requested
            if save_debug_html:
                html_content = await page.content()
                # Ensure out directory exists
                import os
                os.makedirs("out", exist_ok=True)
                with open("out/debug_page.html", "w", encoding="utf-8") as f:
                    f.write(html_content)
                logger.info("Debug HTML saved to out/debug_page.html")
            
            # Extract job details from the iframe
            job_data = await _extract_job_details_from_iframe(iframe_element, url)
            job_data["raw_scrape_timestamp"] = datetime.now().isoformat()
            
            logger.info(f"Successfully scraped job {job_data.get('job_id', 'unknown')}")
            return job_data
            
        except Exception as e:
            logger.error(f"Error scraping job: {str(e)}")
            raise
        finally:
            await browser.close()


async def _extract_job_details_from_iframe(iframe_element, url: str) -> Dict:
    """Extract job details from the iframe element."""
    # Extract job ID from URL
    job_id_match = re.search(r"/jobs/(\d+)/", url)
    job_id = job_id_match.group(1) if job_id_match else "unknown"
    
    # Extract title
    title = await _extract_text_from_iframe(iframe_element, [
        "h1.iCIMS_Header",
        "h1",
        ".jobs-page-header h1",
        "[data-element='job-title']",
        ".iCIMS_JobTitle"
    ])
    
    # Extract location with better selectors
    location = await _extract_text_from_iframe(iframe_element, [
        ".iCIMS_JobHeaderGroup .iCIMS_JobLocation",
        "dd.iCIMS_JobHeaderData:has(span:contains('Location')) span:not(:contains('Job')):not(:contains('Posted')):not(:contains('Location'))",
        "[data-element='job-location']",
        ".jobs-page-location",
        ".icims-location",
        ".job-location"
    ])
    
    # If we still don't have location, try to extract it from the description
    if not location or location == "Unknown Location":
        description_text = await _extract_text_from_iframe(iframe_element, [
            ".iCIMS_InfoMsg_Job",
            "div.icims-job-content",
            ".job-description",
            "[data-element='job-description']",
            ".jobs-page-description",
            ".iCIMS_JobContent"
        ])
        if description_text:
            # Look for location patterns in the description - more specific pattern
            location_match = re.search(r'Engineering Data Analyst\s+in\s+([^\.]+?)(?:,?\s+tied to|,?\s+office|\.|$)', description_text, re.IGNORECASE)
            if location_match:
                location = location_match.group(1).strip()
            else:
                # Fallback pattern
                location_match = re.search(r'(?:in|at)\s+([A-Z][a-z]+(?:,?\s+[A-Z]{2})?)', description_text, re.IGNORECASE)
                if location_match:
                    location = location_match.group(1).strip()
    
    # Extract posted date
    posted_date = await _extract_text_from_iframe(iframe_element, [
        ".iCIMS_JobHeaderGroup .iCIMS_JobPostedDate",
        "[data-element='job-post-date']",
        ".jobs-page-post-date",
        ".icims-post-date",
        ".job-post-date"
    ])
    
    # If we still don't have posted date, try to extract it from the description
    if not posted_date or posted_date == "Unknown Date":
        description_text = await _extract_text_from_iframe(iframe_element, [
            ".iCIMS_InfoMsg_Job",
            "div.icims-job-content",
            ".job-description",
            "[data-element='job-description']",
            ".jobs-page-description",
            ".iCIMS_JobContent"
        ])
        if description_text:
            # Look for date patterns in the description
            # This is a simple pattern - in a real application, you might want to use dateutil.parser
            date_match = re.search(r'(\d{4}-\d{2}-\d{2})', description_text)
            if date_match:
                posted_date = date_match.group(1)
    
    # Normalize posted date to ISO format if possible
    if posted_date:
        posted_date = _normalize_date(posted_date)
    
    # Extract description (both text and HTML)
    description_html = await _extract_html_from_iframe(iframe_element, [
        ".iCIMS_InfoMsg_Job",
        "div.icims-job-content",
        ".job-description",
        "[data-element='job-description']",
        ".jobs-page-description",
        ".iCIMS_JobContent"
    ])
    
    description_text = await _extract_text_from_iframe(iframe_element, [
        ".iCIMS_InfoMsg_Job",
        "div.icims-job-content",
        ".job-description",
        "[data-element='job-description']",
        ".jobs-page-description",
        ".iCIMS_JobContent"
    ])
    
    # Extract apply link
    apply_link = await _extract_attribute_from_iframe(iframe_element, [
        "a.iCIMS_ApplyOnlineButton",
        "a.iCIMS_Anchor.iCIMS_ApplyOnlineButton",
        "a[data-element='apply-button']",
        ".apply-button a",
        "[href*='/apply']",
        "a.iCIMS_ApplyButton"
    ], "href")
    
    # Make apply link absolute
    if apply_link:
        apply_link = urljoin(url, apply_link)
    else:
        # Fallback: construct apply link from job URL
        parsed_url = urlparse(url)
        base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
        apply_link = f"{base_url}/jobs/{job_id}/apply"
    
    return {
        "url": url,
        "job_id": job_id,
        "title": title or "Unknown Title",
        "location": location or "Unknown Location",
        "posted_date": posted_date or "Unknown Date",
        "apply_link": apply_link,
        "description_text": description_text or "",
        "description_html": description_html or "",
    }


async def _extract_text_from_iframe(iframe_element, selectors: list) -> Optional[str]:
    """Extract text content using a list of fallback selectors from iframe."""
    for selector in selectors:
        try:
            element = iframe_element.locator(selector).first
            if await element.count() > 0:
                text = await element.text_content()
                if text and text.strip():
                    # Special handling for location to avoid job ID matches
                    if "location" in selector.lower():
                        # Clean up the text to remove extra whitespace and job ID patterns
                        cleaned_text = re.sub(r'\s+', ' ', text.strip()).strip()
                        # Avoid returning job ID as location
                        if not re.match(r'^\d+-?\d*$', cleaned_text):
                            return cleaned_text
                    else:
                        return text.strip()
        except Exception:
            continue
    return None


async def _extract_html_from_iframe(iframe_element, selectors: list) -> Optional[str]:
    """Extract HTML content using a list of fallback selectors from iframe."""
    for selector in selectors:
        try:
            element = iframe_element.locator(selector).first
            if await element.count() > 0:
                html = await element.inner_html()
                if html and html.strip():
                    return html.strip()
        except Exception:
            continue
    return None


async def _extract_attribute_from_iframe(iframe_element, selectors: list, attribute: str) -> Optional[str]:
    """Extract an attribute value using a list of fallback selectors from iframe."""
    for selector in selectors:
        try:
            element = iframe_element.locator(selector).first
            if await element.count() > 0:
                attr_value = await element.get_attribute(attribute)
                if attr_value and attr_value.strip():
                    return attr_value.strip()
        except Exception:
            continue
    return None


def _normalize_date(date_str: str) -> str:
    """Normalize date string to ISO format if possible."""
    # This is a simple implementation - in a real application,
    # you might want to use dateutil.parser for more robust parsing
    if re.match(r"\d{4}-\d{2}-\d{2}", date_str):
        return date_str  # Already in ISO format
    
    # Add more date normalization logic here if needed
    return date_str
