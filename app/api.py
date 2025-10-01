"""FastAPI application for job scraping."""
import logging
from urllib.parse import unquote

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, HttpUrl

from app.scraper.playwright_scraper import scrape_job
from app.scraper.bs_scraper import scrape_job_bs
from app.scraper.utils import check_robots

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(
    title="Job Scraper API",
    description="API for scraping job postings from iCIMS career portals",
    version="1.0.0",
)


class JobData(BaseModel):
    """Model for job data."""
    url: HttpUrl
    job_id: str
    title: str
    location: str
    posted_date: str
    apply_link: HttpUrl
    description_text: str
    description_html: str
    raw_scrape_timestamp: str


@app.get("/scrape", response_model=JobData)
async def scrape_job_endpoint(
    url: str = Query(..., description="URL of the job posting to scrape")
):
    """
    Scrape a job posting from the given URL.
    
    Args:
        url: URL of the job posting to scrape
        
    Returns:
        Job data extracted from the URL
    """
    # Decode URL if it's encoded
    decoded_url = unquote(url)
    logger.info(f"Received URL: {url}")
    logger.info(f"Decoded URL: {decoded_url}")
    
    if not decoded_url:
        raise HTTPException(status_code=400, detail="URL parameter is required")
    
    try:
        # Check robots.txt
        robots_result = check_robots(decoded_url)
        if robots_result.get("is_disallowed"):
            logger.warning(f"Scraping disallowed by robots.txt for {decoded_url}")
        
        # Try Playwright scraper first
        try:
            logger.info("Attempting Playwright scraping...")
            job_data = await scrape_job(decoded_url, headless=True)
            logger.info(f"Playwright scraping successful: {job_data.get('title', 'Unknown')}")
            return job_data
        except Exception as e:
            # Fallback to BeautifulSoup scraper
            logger.warning(f"Playwright scraper failed, falling back to BeautifulSoup: {str(e)}")
            try:
                logger.info("Attempting BeautifulSoup scraping...")
                job_data = scrape_job_bs(decoded_url)
                logger.info(f"BeautifulSoup scraping successful: {job_data.get('title', 'Unknown')}")
                return job_data
            except Exception as e2:
                logger.error(f"Both scrapers failed: Playwright: {str(e)}, BeautifulSoup: {str(e2)}")
                raise HTTPException(
                    status_code=500,
                    detail=f"Both scrapers failed: Playwright: {str(e)}, BeautifulSoup: {str(e2)}"
                )
                
    except HTTPException:
        raise
    except Exception as e:
        logger.error(f"Error scraping job: {str(e)}", exc_info=True)
        raise HTTPException(status_code=500, detail=f"Error scraping job: {str(e)}")


@app.get("/health")
async def health_check():
    """Health check endpoint."""
    return {"status": "healthy"}