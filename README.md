Overview of the project!!
This project is a web scraper for Ekantipur, built as part of the scraping assignment.
It extracts content from:

Entertainment Section – articles with text and images

Cartoon of the Day – title, author, and cartoon image

This project focuses on dynamic and lazy-loaded content, handling cases where elements might not be immediately available.

Tools Used

Python – main programming language

Playwright – for browser automation and dynamic content handling

Cursor – AI-assisted coding tool used only for debugging and understanding DOM structure

✅ Only tools allowed in the assignment appendix were used.

Features

Handles dynamic page loading and scrolling

Supports lazy-loaded images by reading data-path attributes and constructing URLs

Implements safe error handling to avoid crashes on missing elements

Outputs scraped data in structured JSON format (output.json)

Project Structure
.
├── scraper.py       # Main scraping script
├── output.json      # JSON output with scraped data
└── README.md        # Project documentation

Usage

Install dependencies:

pip install playwright
playwright install


Run the scraper:

python scraper.py


Check output.json for the results.

Learning Outcomes

This project helped me learn:

Browser-based web scraping techniques

Handling dynamic and lazy-loaded content

Debugging scraping issues using Cursor

Writing robust scripts with proper error handling

Notes

This was my first web scraping project, completed as a learning exercise.

All logic decisions and final implementation were done personally, with Cursor used only for guidance.