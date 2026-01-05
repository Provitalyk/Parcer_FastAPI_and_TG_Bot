import requests
import feedparser
import os
from typing import List, Dict
from dotenv import load_dotenv


load_dotenv()

API_KEY = os.getenv("API_KEY")

RSS_FEEDS = {
    "habr": "https://habr.com/ru/rss/best/daily/",
    "lenta": "https://lenta.ru/rss",
    "rbk": "https://rssexport.rbc.ru/rbcnews/news/30/full.rss"
}


def get_news(query: str, source: str = "gnews", max_articles: int = 5) -> List[Dict]:
    """
    Получает новости из выбранного источника
    """
    print(f" [DEBUG] Запрос: '{query}', Источник: {source}")
    query = query.strip()
    if not query:
        return []

    if source == "gnews":
        return get_news_from_gnews(query, max_articles)
    elif source == "habr":
        return get_news_from_habr(query, max_articles)
    elif source == "lenta":
        return get_news_from_lenta(query, max_articles)
    elif source == "rbk":
        return get_news_from_rbk(query, max_articles)
    else:
        return get_news_from_gnews(query, max_articles)


def get_news_from_gnews(query: str, max_articles: int) -> List[Dict]:
    if not API_KEY:
        return []
    try:
        response = requests.get(
            "https://gnews.io/api/v4/search",
            params={"q": query, "lang": "ru", "country": "ru", "max": max_articles, "token": API_KEY},
        )
        if response.status_code == 200:
            return response.json().get("articles", [])
    except Exception as e:
        print(f"GNews: {e}")
    return []


def get_news_from_habr(query: str, max_articles: int) -> List[Dict]:
    return parse_rss(query, RSS_FEEDS["habr"], "Habr", max_articles)


def get_news_from_lenta(query: str, max_articles: int) -> List[Dict]:
    return parse_rss(query, RSS_FEEDS["lenta"], "Lenta.ru", max_articles)


def get_news_from_rbk(query: str, max_articles: int) -> List[Dict]:
    return parse_rss(query, RSS_FEEDS["rbk"], "РБК", max_articles)


def parse_rss(query: str, url: str, source_name: str, max_articles: int) -> List[Dict]:
    try:
        feed = feedparser.parse(url)
        matches = []
        query_lower = query.lower()

        for entry in feed.entries:
            title = entry.get("title", "").lower()
            summary = entry.get("summary", "").lower()

            if query_lower in title or query_lower in summary:
                matches.append({
                    "title": entry.get("title", "Без названия"),
                    "description": entry.get("summary", "Нет описания"),
                    "url": entry.get("link", "#"),
                    "publishedAt": entry.get("published", "Не указана"),
                    "source": {"name": source_name}
                })
            if len(matches) >= max_articles:
                break
        return matches
    except Exception as e:
        print(f"RSS ({source_name}): {e}")
        return []