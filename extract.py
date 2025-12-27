import time
import random
import pandas as pd
from pathlib import Path
from playwright.sync_api import sync_playwright

def extract_tweet(article):
    """Extract only timestamp and text from an <article> node"""
    try:
        time_el = article.query_selector("time")
        timestamp = time_el.get_attribute("datetime") if time_el else None

        text_el = article.query_selector('div[data-testid="tweetText"]')
        text = text_el.inner_text().strip() if text_el else ""

        if timestamp and text:
            return {
                "timestamp": timestamp,
                "text": text,
            }
        return None
    except Exception:
        return None


def scrape_tweets(query, max_tweets=4000, output_file="tweets.csv", storage_state="storage_state.json"):
    tweets = []
    seen = set()  # to avoid duplicates

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)  # set True if you want it silent
        context = browser.new_context(storage_state=storage_state)
        page = context.new_page()

        # Build the search URL
        from urllib.parse import quote
        search_url = f"https://twitter.com/search?q={quote(query)}&f=live"
        print("Opening:", search_url)

        # Load page and wait for tweets
        page.goto(search_url, wait_until="domcontentloaded", timeout=120000)
        page.wait_for_selector("article", timeout=60000)

        last_count = 0
        idle_scrolls = 0
        while len(tweets) < max_tweets:
            articles = page.query_selector_all("article")
            for art in articles:
                t = extract_tweet(art)
                if t:
                    uniq = (t["timestamp"], t["text"])
                    if uniq not in seen:
                        tweets.append(t)
                        seen.add(uniq)
                        if len(tweets) % 500 == 0:
                            print(f" Collected {len(tweets)} tweets...")

            # Stop if no new tweets after several scrolls
            if len(tweets) == last_count:
                idle_scrolls += 1
            else:
                idle_scrolls = 0
            if idle_scrolls > 15:  # allow more scrolls for bigger dataset
                print(" No new tweets loading, stopping.")
                break
            last_count = len(tweets)

            # Scroll down
            page.evaluate("window.scrollBy(0, document.body.scrollHeight)")
            time.sleep(random.uniform(1, 2))

        browser.close()

    # Save results
    df = pd.DataFrame(tweets)
    Path(output_file).parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(output_file, index=False, encoding="utf-8")
    print(f" Saved {len(df)} tweets to {output_file}")


if __name__ == "__main__":
    # Example: Use a broad query to maximize random tweets
    scrape_tweets("a OR e OR i OR o OR u since:2025-01-01 until:2025-09-27", 
                  max_tweets=4000, 
                  output_file="tweets_sample_4k.csv")
