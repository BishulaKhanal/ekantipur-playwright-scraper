from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from urllib.parse import quote
import json

BASE_URL = "https://ekantipur.com"
ENTERTAINMENT_URL = "https://ekantipur.com/entertainment"

def safe_text(element):
    """Safely extract text from an element."""
    if element is None:
        return None
    text = element.text_content()
    return text.strip() if text else None

def _normalize_image_url(raw: str | None, base_url: str = BASE_URL) -> str | None:
    """Turn a raw attribute value into an absolute image URL, or None if invalid."""
    if not raw or not raw.strip():
        return None
    raw = raw.strip()
    # Skip placeholders (lazy-load sites often put these in src)
    if raw.startswith("data:") or raw == "#":
        return None
    # Already absolute
    if raw.startswith("http://") or raw.startswith("https://"):
        return raw
    # Protocol-relative (//cdn.example.com/...)
    if raw.startswith("//"):
        return "https:" + raw
    # Site-relative (/path/...)
    if raw.startswith("/"):
        return base_url.rstrip("/") + raw
    return raw


def _data_path_to_url(v):
    """Build full image URL from ekantipur data-path (e.g. news/kantipur/2026/third-party/image.png)."""
    if not v or not v.strip():
        return None
    v = v.strip()
    if v.startswith("http://") or v.startswith("https://"):
        return v
    return f"https://assets-cdn.ekantipur.com/uploads/source/{v}"


THUMB_BASE = "https://assets-cdn-api.ekantipur.com/thumb.php"

def _is_thumb_url(url: str | None) -> bool:
    """True if URL is ekantipur's real thumbnail (thumb.php)."""
    return bool(url and "thumb.php" in url)


def _data_path_to_thumb_url(data_path: str | None) -> str | None:
    """Build thumb.php URL from data-path (lazy-loaded case)."""
    direct = _data_path_to_url(data_path)
    if not direct:
        return None
    return f"{THUMB_BASE}?src={quote(direct, safe='')}&w=301&h=0"


def extract_image_url(img_element, card_element=None):
    """Extract thumbnail URL. Only returns thumb.php URLs. Uses src when present, else data-path (img or parent)."""
    if not img_element:
        return None

    # 1) src / currentSrc already thumb.php (fully loaded)
    src = img_element.get_attribute("src")
    if _is_thumb_url(src):
        return _normalize_image_url(src)
    try:
        current = img_element.evaluate("el => el.currentSrc || el.src")
        if _is_thumb_url(current):
            return current
    except Exception:
        pass

    # 2) data-path on img or parent → build thumb.php URL (lazy)
    data_path = img_element.get_attribute("data-path")
    if not data_path and card_element:
        el = card_element.query_selector("[data-path]")
        if el:
            data_path = el.get_attribute("data-path")
    return _data_path_to_thumb_url(data_path)

def extract_entertainment_news(page):
    news_data = []

    print("[scraper] Navigating to Entertainment section...")
    page.goto(ENTERTAINMENT_URL, timeout=60000)
    page.wait_for_load_state("domcontentloaded")

    # Cards: article elements in main section (matches DOM: main > section > ... > article)
    page.wait_for_selector("main section article, div.teaser", timeout=15000)
    # Scroll down so articles 4 and 5 are in the DOM (lazy / below fold)
    for _ in range(4):
        page.evaluate("window.scrollBy(0, window.innerHeight)")
        page.wait_for_timeout(400)
    page.evaluate("window.scrollTo(0, 0)")
    page.wait_for_timeout(500)

    cards = page.query_selector_all("main section article")[:5]
    if not cards:
        cards = page.query_selector_all("div.teaser")[:5]

    for i, card in enumerate(cards, 1):
        title = safe_text(card.query_selector("h2 a, h3 a"))

        image_url = None
        # Image is at div.image > figure > a > img (matches entertainment section DOM)
        img_el = card.query_selector("div.image figure a img")
        if img_el:
            try:
                image_url = img_el.evaluate("el => el.currentSrc || el.src")
            except Exception:
                image_url = img_el.get_attribute("src")
        # Fallback: build from data-path when img not yet loaded
        if not image_url or "thumb.php" not in (image_url or ""):
            data_el = card.query_selector("[data-path]")
            if data_el:
                data_path = data_el.get_attribute("data-path")
                if data_path:
                    image_url = (
                        "https://assets-cdn-api.ekantipur.com/thumb.php"
                        "?src=https://assets-cdn.ekantipur.com/uploads/source/"
                        + quote(data_path, safe="")
                        + "&w=301&h=0"
                    )

        news_data.append({
            "title": title,
            "image_url": image_url,
            "category": "Entertainment",
            "author": safe_text(card.query_selector(".author"))
        })

        print(f"\n[scraper] Article {i}")
        print(f"  Title: {title}")
        print(f"  Image: {image_url}")

    return news_data



def extract_cartoon_of_the_day(page):
    """Extract cartoon of the day."""
    cartoon = {
        "title": None,
        "image_url": None,
        "author": None
    }
    
    try:
        print("\n[scraper] Navigating to homepage for cartoon...")
        page.goto(BASE_URL, timeout=60000)
        page.wait_for_load_state("domcontentloaded")
        page.wait_for_timeout(3000)
        
        # Scroll to find cartoon
        print("[scraper] Scrolling to find cartoon...")
        for i in range(8):
            page.evaluate("window.scrollBy(0, window.innerHeight)")
            page.wait_for_timeout(800)
        
        # Find cartoon caption
        caption_el = page.query_selector("p.cartoon-caption")
        
        if caption_el:
            caption_text = safe_text(caption_el)
            print(f"[scraper] Found caption: {caption_text[:60]}...")
            
            # Parse title and author
            if caption_text:
                if " - " in caption_text:
                    parts = caption_text.rsplit(" - ", 1)
                    cartoon["title"] = parts[0].strip()
                    cartoon["author"] = parts[1].strip()
                elif ":" in caption_text:
                    parts = caption_text.split(":", 1)
                    cartoon["title"] = parts[0].strip()
                    if len(parts) > 1:
                        cartoon["author"] = parts[1].strip()
                else:
                    cartoon["title"] = caption_text
            
            # Find image - try parent container
            parent = caption_el.evaluate_handle("el => el.parentElement")
            if parent:
                img_el = page.query_selector("p.cartoon-caption").evaluate_handle(
                    "el => el.parentElement.querySelector('img')"
                )
                if img_el:
                    cartoon["image_url"] = extract_image_url(img_el.as_element())
        
        # Alternative: try direct img search
        if not cartoon["image_url"]:
            img_el = page.query_selector(".cartoon img, img[alt*='cartoon'], img[alt*='व्यंग्य']")
            if img_el:
                cartoon["image_url"] = extract_image_url(img_el)
        
        print(f"[scraper] Cartoon extracted:")
        print(f"  Title: {cartoon['title']}")
        print(f"  Image: {cartoon['image_url']}")
        print(f"  Author: {cartoon['author']}")
        
    except Exception as e:
        print(f"[scraper] Error in cartoon extraction: {e}")
        import traceback
        traceback.print_exc()
    
    return cartoon

def main():
    """Main scraper execution."""
    print("=" * 70)
    print("[scraper] Starting Ekantipur scraper")
    print("=" * 70)
    
    try:
        with sync_playwright() as p:
            # Launch browser
            browser = p.chromium.launch(
                headless=False,  # Set to True to hide browser
                args=['--disable-blink-features=AutomationControlled']
            )
            
            # Create context with headers
            context = browser.new_context(
                user_agent='Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
                viewport={'width': 1920, 'height': 1080}
            )
            
            page = context.new_page()
            
            # Extract data
            print("\n" + "=" * 70)
            print("TASK 1: ENTERTAINMENT NEWS")
            print("=" * 70)
            entertainment_news = extract_entertainment_news(page)
            
            # Wait before moving to cartoon
            print("\n" + "=" * 70)
            print("Waiting 3 seconds before extracting cartoon...")
            print("=" * 70)
            page.wait_for_timeout(3000)
            
            print("\n" + "=" * 70)
            print("TASK 2: CARTOON OF THE DAY")
            print("=" * 70)
            cartoon_of_the_day = extract_cartoon_of_the_day(page)
            
            # Close browser
            browser.close()
            print("\n" + "=" * 70)
            print("[scraper] Browser closed")
            
            # Prepare output
            output = {
                "entertainment_news": entertainment_news,
                "cartoon_of_the_day": cartoon_of_the_day
            }
            
            # Save JSON
            with open("output.json", "w", encoding="utf-8") as f:
                json.dump(output, f, ensure_ascii=False, indent=2)
            
            print(f"[scraper] ✓ Data saved to output.json")
            print("=" * 70)
            
            # Summary
            print("\nSummary:")
            print(f"  Entertainment articles: {len(entertainment_news)}")
            images_found = sum(1 for a in entertainment_news if a['image_url'])
            print(f"  Articles with images: {images_found}/5")
            print(f"  Cartoon found: {'Yes' if cartoon_of_the_day['image_url'] else 'No'}")
            
            # Print article details
            print("\nArticle Image URLs:")
            for i, article in enumerate(entertainment_news, 1):
                status = "✓" if article['image_url'] else "✗"
                url = article['image_url'][:60] if article['image_url'] else "NULL"
                print(f"  {status} Article {i}: {url}")
            
            print()
            
    except Exception as e:
        print(f"\n[scraper] ✗ Fatal error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()