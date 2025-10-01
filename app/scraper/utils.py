"""Utility functions for the scraper."""
import logging
import time
from typing import Dict
from urllib.parse import urlparse

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logger = logging.getLogger(__name__)


def setup_logging(level: str = "INFO"):
    """Set up basic logging configuration."""
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    )


def get_session_with_retries() -> requests.Session:
    """
    Create a requests session with retry strategy.
    
    Returns:
        Configured requests session
    """
    session = requests.Session()
    
    # Define retry strategy
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
    )
    
    # Mount adapter with retry strategy
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    
    return session


def check_robots(url: str, user_agent: str = "*") -> Dict:
    """
    Check robots.txt for the given URL to see if scraping is allowed.
    
    Args:
        url: The URL to check
        user_agent: The user agent to check for (default: *)
        
    Returns:
        Dictionary with robots.txt check results
    """
    try:
        parsed_url = urlparse(url)
        base_url = f"{parsed_url.scheme}://{parsed_url.netloc}"
        robots_url = f"{base_url}/robots.txt"
        
        session = get_session_with_retries()
        response = session.get(robots_url, timeout=10)
        
        if response.status_code == 200:
            lines = response.text.splitlines()
            user_agent_section = False
            disallow_paths = []
            
            for line in lines:
                line = line.strip()
                
                if line.lower().startswith("user-agent:"):
                    ua = line.split(":", 1)[1].strip()
                    user_agent_section = (ua == user_agent or ua == "*")
                
                elif user_agent_section and line.lower().startswith("disallow:"):
                    path = line.split(":", 1)[1].strip()
                    if path:
                        disallow_paths.append(path)
            
            # Check if the job path is disallowed
            job_path = parsed_url.path
            is_disallowed = any(job_path.startswith(path) for path in disallow_paths)
            
            result = {
                "robots_url": robots_url,
                "user_agent": user_agent,
                "disallow_paths": disallow_paths,
                "is_disallowed": is_disallowed,
                "checked": True
            }
            
            if is_disallowed:
                logger.warning(f"Robots.txt disallows scraping of {job_path}")
            else:
                logger.info(f"Robots.txt allows scraping of {job_path}")
                
            return result
        else:
            logger.warning(f"Could not fetch robots.txt (status code: {response.status_code})")
            return {
                "robots_url": robots_url,
                "user_agent": user_agent,
                "disallow_paths": [],
                "is_disallowed": False,
                "checked": False
            }
            
    except Exception as e:
        logger.error(f"Error checking robots.txt: {str(e)}")
        return {
            "robots_url": f"{urlparse(url).scheme}://{urlparse(url).netloc}/robots.txt",
            "user_agent": user_agent,
            "disallow_paths": [],
            "is_disallowed": False,
            "checked": False,
            "error": str(e)
        }


def normalize_url(url: str) -> str:
    """
    Normalize URL by ensuring it has a scheme.
    
    Args:
        url: The URL to normalize
        
    Returns:
        Normalized URL
    """
    if not url.startswith(("http://", "https://")):
        return f"https://{url}"
    return url


def sleep_between_requests(delay: float = 1.0):
    """
    Sleep for the specified delay to be respectful to the server.
    
    Args:
        delay: Delay in seconds
    """
    if delay > 0:
        time.sleep(delay)