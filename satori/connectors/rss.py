from email.utils import parsedate_to_datetime
from html.parser import HTMLParser
from urllib.parse import urlsplit
from xml.etree.ElementTree import Element

from defusedxml.ElementTree import fromstring

from satori.schemas import SourceDocument

FEED_URL = "https://huggingface.co/blog/feed.xml"
# A feed is associated with its publisher and permitted article URLs.
FEEDS = {
    FEED_URL: ("Hugging Face Blog", "/blog/"),
    "https://openai.com/news/rss.xml": ("OpenAI", "/"),
    "https://blog.google/innovation-and-ai/technology/ai/rss/": ("Google AI", "/"),
    "https://www.microsoft.com/en-us/research/feed/": (
        "Microsoft Research",
        "/en-us/research/",
    ),
}


class SummaryText(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts = []

    def handle_data(self, data):
        self.parts.append(data)


def entries(payload: bytes) -> list[Element]:
    root = fromstring(payload, forbid_dtd=True)
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise ValueError("Expected an RSS channel")
    return channel.findall("item")


def normalize(item: Element, feed: str = FEED_URL) -> SourceDocument:
    publisher, prefix = FEEDS[feed]
    link = (item.findtext("link") or "").strip()
    url = urlsplit(link)
    if (
        url.scheme != "https"
        or url.netloc != urlsplit(feed).netloc
        or not url.path.startswith(prefix)
    ):
        raise ValueError("Unexpected article URL for this publisher")
    published = parsedate_to_datetime(item.findtext("pubDate") or "")
    text = SummaryText()
    text.feed(item.findtext("description") or "")
    return SourceDocument(
        source="rss",
        type="article",
        version=1,
        external_id=(item.findtext("guid") or link).strip()
        if feed == FEED_URL
        else link,
        canonical_url=link,
        title=item.findtext("title") or "",
        abstract=" ".join(" ".join(text.parts).split())[:1600],
        authors=[publisher],
        topics=["Industry"],
        primary_topic="Industry",
        published_at=published,
        updated_at=published,
    )
