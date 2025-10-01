![Python](https://img.shields.io/badge/python-3670A0?style=for-the-badge&logo=python&logoColor=ffdd54)

# Job Scraper

This is a web scraper solution that extracts job postings from iCIMS career portals. The project demonstrates proficiency in web scraping, Python development, and containerization.

## Features

- **Playwright-based Scraper**: Uses Playwright for scraping dynamic content from iCIMS job portals
- **BeautifulSoup Fallback**: Includes a BeautifulSoup-based fallback scraper for static content
- **FastAPI Web API**: RESTful API endpoint for scraping job postings
- **CLI Interface**: Command-line interface with multiple options
- **Docker Support**: Containerized application for easy deployment

## Project Structure

```
job-scraper/
├── app/
│   ├── scraper/
│   │   ├── playwright_scraper.py
│   │   ├── bs_scraper.py
│   │   └── utils.py
│   └── api.py
├── scripts/
│   └── run_scrape.py
├── Dockerfile
├── requirements.txt
└── README.md
```

## Requirements

- Python 3.11+
- Playwright browsers

## Installation

1. Clone the repository:
   ```bash
   git clone <repository-url>
   cd job-scraper
   ```

2. Create a virtual environment:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```

4. Install Playwright browsers:
   ```bash
   playwright install --with-deps
   ```

## Usage

### CLI

Scrape a job posting and save to a JSON file:
```bash

python scripts/run_scrape.py --url "YOUR_JOB_URL_HERE"

python scripts/run_scrape.py --url "https://careers-aeieng.icims.com/jobs/5417/engineering-data-analyst/job?mobile=false&width=1920&height=500&bga=true&needsRedirect=false&jan1offset=330&jun1offset=330"
```

CLI Options:
- `--url`: URL of the job posting to scrape (required)
- `--out`: Output file path (optional, defaults to output/job_data_TIMESTAMP.json)
- `--headless/--no-headless`: Run browser in headless mode (default: True)
- `--timeout`: Timeout in milliseconds (default: 30000)
- `--use-fallback`: Use BeautifulSoup fallback scraper
- `--ignore-robots`: Ignore robots.txt restrictions
- `--sleep-between-requests`: Delay between requests in seconds (default: 1.0)

### API

Start the FastAPI server:
```bash
uvicorn app.api:app --reload
```

Access the scrape endpoint:
```
GET http://127.0.0.1:8000/scrape?url=YOUR_JOB_URL_HERE
```

## Docker

Build and run with Docker:
```bash
docker build -t job-scraper .
docker run -p 8000:8000 job-scraper
```

## Example Output

The scraper produces JSON output in the "output" folder with the following structure:
```json
{
  "url": "https://careers-aeieng.icims.com/jobs/5417/engineering-data-analyst/job?mobile=false&width=1920&height=500&bga=true&needsRedirect=false&jan1offset=330&jun1offset=330",
  "job_id": "5417",
  "title": "Engineering Data Analyst",
  "location": "US-IL-Rockford",
  "posted_date": "Unknown Date",
  "apply_link": "https://careers-aeieng.icims.com/jobs/5417/apply",
  "description_text": "Full job description plain-text ...",
  "description_html": "<div class='icims-job-content'>...</div>",
  "raw_scrape_timestamp": "2025-09-30T12:34:56+05:30"
}
```

## Technical Implementation

### Playwright Scraper
- Handles JavaScript-heavy iCIMS pages
- Properly waits for content to load
- Extracts content from iframes
- Uses multiple selector strategies for robustness

### BeautifulSoup Fallback
- Lightweight fallback for static content
- Handles iframe detection and content extraction
- Provides basic scraping capabilities without browser automation

### API Implementation
- FastAPI-based RESTful service
- Automatic OpenAPI documentation
- Error handling and validation
- Health check endpoint

## Legal Compliance

This tool is designed for educational purposes. Before using it in production:
- Verify compliance with the target site's Terms of Service
- Respect robots.txt directives
- Implement appropriate rate limiting
- Ensure data usage complies with applicable laws
