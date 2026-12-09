from email.utils import parsedate_to_datetime
from urllib.parse import urlsplit
from xml.etree.ElementTree import Element

from defusedxml.ElementTree import fromstring

from satori.schemas import SourceDocument

FEED_URL = "https://huggingface.co/blog/feed.xml"


def entries(payload: bytes) -> list[Element]:
    root = fromstring(payload, forbid_dtd=True)
    channel = root.find("channel")
    if root.tag != "rss" or channel is None:
        raise ValueError("Expected an RSS channel")
    return channel.findall("item")


def normalize(item: Element) -> SourceDocument:
    link = (item.findtext("link") or "").strip()
    url = urlsplit(link)
    if (
        url.scheme != "https"
        or url.netloc != "huggingface.co"
        or not url.path.startswith("/blog/")
    ):
        raise ValueError("Expected a Hugging Face blog URL")
    published = parsedate_to_datetime(item.findtext("pubDate") or "")
    return SourceDocument(
        source="rss",
        type="article",
        version=1,
        external_id=(item.findtext("guid") or link).strip(),
        canonical_url=link,
        title=item.findtext("title") or "",
        abstract="",
        authors=["Hugging Face Blog"],
        topics=["Industry"],
        primary_topic="Industry",
        published_at=published,
        updated_at=published,
    )
