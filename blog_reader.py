from __future__ import annotations
import re
from urllib.parse import urlparse
import requests
from bs4 import BeautifulSoup

DEFAULT_BLOG = "https://honeyvig.blogspot.com/"
HEADERS = {"User-Agent": "HoneyVig-Wav2Lip-Desktop/2.0 (+Blogger feed reader)"}


def clean_html(html: str) -> str:
    soup = BeautifulSoup(html or "", "html.parser")
    for tag in soup(["script", "style", "noscript", "iframe", "svg", "nav", "footer", "header"]):
        tag.decompose()
    for br in soup.find_all("br"):
        br.replace_with("\n")
    for tag in soup.find_all(["p", "div", "li", "h1", "h2", "h3", "h4", "blockquote"]):
        tag.append("\n")
    text = soup.get_text(" ", strip=True)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\s*\n\s*", "\n", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def fetch_posts(blog_url: str = DEFAULT_BLOG, limit: int = 60) -> list[dict]:
    root = blog_url.strip().rstrip("/")
    if not root.startswith(("http://", "https://")):
        root = "https://" + root
    parsed = urlparse(root)
    if not parsed.netloc:
        raise ValueError("Enter a valid Blogger address, such as https://honeyvig.blogspot.com/")
    url = f"{root}/feeds/posts/default?alt=json&max-results={max(1, min(int(limit), 150))}"
    response = requests.get(url, headers=HEADERS, timeout=35)
    response.raise_for_status()
    data = response.json()
    entries = data.get("feed", {}).get("entry", [])
    posts = []
    for entry in entries:
        title = entry.get("title", {}).get("$t", "Untitled post")
        published = entry.get("published", {}).get("$t", "")
        content = entry.get("content", {}).get("$t") or entry.get("summary", {}).get("$t", "")
        links = entry.get("link", [])
        post_url = next((x.get("href", "") for x in links if x.get("rel") == "alternate"), "")
        text = clean_html(content)
        if title and text:
            posts.append({"title": title, "url": post_url, "published": published, "text": text})
    return posts


def fetch_post_url(url: str) -> dict:
    if not url.strip().startswith(("http://", "https://")):
        raise ValueError("Paste a full https:// Blogger post URL.")
    response = requests.get(url, headers=HEADERS, timeout=35)
    response.raise_for_status()
    soup = BeautifulSoup(response.text, "html.parser")
    title_tag = soup.select_one("h1.post-title") or soup.find("h1") or soup.find("title")
    title = title_tag.get_text(" ", strip=True) if title_tag else "HoneyVig Tutorial"
    body = soup.select_one(".post-body") or soup.select_one("article") or soup.body
    text = clean_html(str(body) if body else response.text)
    if len(text) < 20:
        raise ValueError("The page loaded, but no article text could be extracted. Copy and paste the text into the editor instead.")
    return {"title": title, "url": url, "published": "", "text": text}
