"""Curated, public space-science feeds used by ASTRA Discover.

Add a source only after checking its publisher, feed terms, stability and attribution.
"""
FEED_SOURCES = (
    {"name": "NASA News", "publisher": "NASA", "kind": "official", "url": "https://www.nasa.gov/feed/", "category": "missions"},
    {"name": "JAXA Press Releases", "publisher": "JAXA", "kind": "official", "url": "https://global.jaxa.jp/rss/press.rdf", "category": "missions"},
    {"name": "ESA Space News", "publisher": "ESA", "kind": "official", "url": "https://www.esa.int/rssfeed/Our_Activities/Space_News", "category": "missions"},
    {"name": "JPL News", "publisher": "NASA JPL", "kind": "official", "url": "https://www.jpl.nasa.gov/feeds/news/", "category": "research"},
    {"name": "CNEOS News", "publisher": "NASA CNEOS", "kind": "official", "url": "https://cneos.jpl.nasa.gov/feed/news.xml", "category": "solar-system"},
)
SPACEFLIGHT_NEWS_API = "https://api.spaceflightnewsapi.net/v4/articles/"
