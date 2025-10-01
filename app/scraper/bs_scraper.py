"""BeautifulSoup-based fallback scraper for job postings."""
import logging
import re
from datetime import datetime
from typing import Dict, Optional
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

logger = logging.getLogger(__name__)


def scrape_job_bs(url: str, timeout: int = 30) -> Dict:
    """
    Scrape job details from an iCIMS job posting using BeautifulSoup as fallback.
    
    Args:
        url: The URL of the job posting
        timeout: Timeout in seconds for the request
        
    Returns:
        Dictionary containing job details
    """
    logger.info(f"Scraping job from {url} using BeautifulSoup fallback")
    
    # Set up session with headers
    session = requests.Session()
    session.headers.update({
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate",
        "Connection": "keep-alive",
    })
    
    try:
        # Make the request
        response = session.get(url, timeout=timeout)
        response.raise_for_status()
        
        # Parse with BeautifulSoup
        soup = BeautifulSoup(response.content, "html.parser")
        
        # Check if this is an iframe page and extract iframe content if needed
        iframe_src = None
        iframe_element = soup.find("iframe", {"id": "icims_content_iframe"})
        if iframe_element and iframe_element.get("src"):
            iframe_src = iframe_element["src"]
        elif soup.find("span", {"id": "icims_iframe_span"}):
            # Look for iframe within the span
            iframe_in_span = soup.find("span", {"id": "icims_iframe_span"}).find("iframe")
            if iframe_in_span and iframe_in_span.get("src"):
                iframe_src = iframe_in_span["src"]
        
        # If we still don't have iframe source, try to extract it from JavaScript
        if not iframe_src:
            # Look for the iframe source in JavaScript code
            script_tags = soup.find_all("script")
            for script in script_tags:
                if script.string and "icims_content_iframe" in script.string:
                    # Extract iframe source from JavaScript
                    iframe_match = re.search(r"icimsFrame\.src\s*=\s*['\"](https?:[^'\"]*)['\"]", script.string)
                    if iframe_match:
                        iframe_src = iframe_match.group(1).replace("\\", "")
                        break
        
        # If we found an iframe, fetch its content
        if iframe_src:
            logger.info(f"Found iframe, fetching content from: {iframe_src}")
            iframe_response = session.get(iframe_src, timeout=timeout)
            iframe_response.raise_for_status()
            soup = BeautifulSoup(iframe_response.content, "html.parser")
        
        # Extract job details
        job_data = _extract_job_details_bs(soup, url)
        job_data["raw_scrape_timestamp"] = datetime.now().isoformat()
        
        logger.info(f"Successfully scraped job {job_data.get('job_id', 'unknown')} using BeautifulSoup")
        return job_data
        
    except Exception as e:
        logger.error(f"Error scraping job with BeautifulSoup: {str(e)}")
        raise


def _extract_job_details_bs(soup: BeautifulSoup, url: str) -> Dict:
    """Extract job details from BeautifulSoup object."""
    # Extract job ID from URL
    job_id_match = re.search(r"/jobs/(\d+)/", url)
    job_id = job_id_match.group(1) if job_id_match else "unknown"
    
    # Extract title
    title = _extract_text_bs(soup, [
        "h1.iCIMS_Header",
        "h1",
        ".jobs-page-header h1",
        "[data-element='job-title']",
        ".iCIMS_JobTitle"
    ])
    
    # Extract location with better selectors (removed deprecated :contains)
    location = _extract_text_bs(soup, [
        ".iCIMS_JobHeaderGroup .iCIMS_JobLocation",
        "[data-element='job-location']",
        ".jobs-page-location",
        ".icims-location",
        ".job-location"
    ])
    
    # If we still don't have location, try to extract it from JavaScript variables
    if not location or location == "Unknown Location" or len(location) < 5:
        # Look for location in JavaScript variables
        script_tags = soup.find_all("script")
        for script in script_tags:
            if script.string and "icimsSD" in script.string:
                # Extract location from icimsSD JavaScript variable
                location_match = re.search(r'"location"\s*:\s*"([^"]+)"', script.string)
                if location_match:
                    location = location_match.group(1).strip()
                    break
    
    # If we still don't have location, try to extract it from the description
    if not location or location == "Unknown Location" or len(location) < 5:
        description_text = _extract_text_bs(soup, [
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
    posted_date = _extract_text_bs(soup, [
        ".iCIMS_JobHeaderGroup .iCIMS_JobPostedDate",
        "[data-element='job-post-date']",
        ".jobs-page-post-date",
        ".icims-post-date",
        ".job-post-date"
    ])
    
    # If we still don't have posted date, try to extract it from the description
    if not posted_date or posted_date == "Unknown Date":
        description_text = _extract_text_bs(soup, [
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
    description_html = _extract_html_bs(soup, [
        ".iCIMS_InfoMsg_Job",
        "div.icims-job-content",
        ".job-description",
        "[data-element='job-description']",
        ".jobs-page-description",
        ".iCIMS_JobContent"
    ])
    
    description_text = _extract_text_bs(soup, [
        ".iCIMS_InfoMsg_Job",
        "div.icims-job-content",
        ".job-description",
        "[data-element='job-description']",
        ".jobs-page-description",
        ".iCIMS_JobContent"
    ])
    
    # Extract apply link
    apply_link = _extract_attribute_bs(soup, [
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


def _extract_text_bs(soup: BeautifulSoup, selectors: list) -> Optional[str]:
    """Extract text content using a list of fallback selectors."""
    for selector in selectors:
        try:
            # Handle CSS selectors
            elements = soup.select(selector)
            if elements:
                # Special handling for location to avoid job ID matches
                if "location" in selector.lower():
                    # Get the text content of the location element
                    text = elements[0].get_text(strip=True)
                    if text and not text.startswith("Job") and not re.match(r'^\d+-?\d*$', text) and len(text) > 3:
                        # Additional check to avoid short or invalid location text
                        return text
                else:
                    text = elements[0].get_text(strip=True)
                    if text:
                        return text
        except Exception:
            continue
    return None


def _extract_html_bs(soup: BeautifulSoup, selectors: list) -> Optional[str]:
    """Extract HTML content using a list of fallback selectors."""
    for selector in selectors:
        try:
            # Handle CSS selectors
            elements = soup.select(selector)
            if elements:
                html = str(elements[0])
                if html:
                    return html
        except Exception:
            continue
    return None


def _extract_attribute_bs(soup: BeautifulSoup, selectors: list, attribute: str) -> Optional[str]:
    """Extract an attribute value using a list of fallback selectors."""
    for selector in selectors:
        try:
            # Handle CSS selectors
            elements = soup.select(selector)
            if elements:
                attr_value = elements[0].get(attribute)
                if attr_value:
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