#!/usr/bin/env python3
"""Check the authored resource library against the built site (standard library only)."""
import argparse
import collections
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
from urllib.parse import unquote, urlsplit
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parent.parent


class Document(HTMLParser):
    def __init__(self, text):
        super().__init__()
        self.ids = []
        self.links = []
        self.meta = {}
        self.canonical = None
        self.h1 = []
        self._h1 = False
        self._schema = False
        self.schemas = []
        self.schema_text = ''
        self.feed(text)

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if 'id' in a:
            self.ids.append(a['id'])
        if tag == 'a' and a.get('href'):
            self.links.append(a['href'])
        if tag == 'meta':
            self.meta[a.get('name') or a.get('property')] = a.get('content')
        if tag == 'link' and a.get('rel') == 'canonical':
            self.canonical = a['href']
        if tag == 'h1':
            self._h1 = True
            self.h1.append('')
        if tag == 'script' and a.get('type') == 'application/ld+json':
            self._schema = True
            self.schema_text = ''

    def handle_data(self, data):
        if self._h1:
            self.h1[-1] += data
        if self._schema:
            self.schema_text += data

    def handle_endtag(self, tag):
        if tag == 'h1':
            self._h1 = False
        if tag == 'script' and self._schema:
            self.schemas.append(json.loads(self.schema_text))
            self._schema = False


def check(site, base, preview):
    articles = [json.loads(f.read_text()) for f in sorted((ROOT / 'scripts/content/articles').glob('*.json'))]
    assert 50 <= len(articles) <= 100, 'Expected 50–100 new articles'
    for field in ('handle', 'title', 'seo_description', 'target_query', 'html'):
        values = [a[field] for a in articles]
        assert len(values) == len(set(values)), 'Duplicate article ' + field
    all_handles = {a['handle'] for a in articles}
    all_handles.update(a['handle'] for a in json.loads((ROOT / 'scripts/catalog.json').read_text())['articles'])
    sitemap = {e.text for e in ET.parse(site / 'sitemap.xml').iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')}
    hub = Document((site / 'blogs/resources.html').read_text())
    search_js = next((site / 'assets').glob('search.*.js')).read_text()
    search_index = json.loads(re.search(r'window.OSC_SEARCH=(.*);\n', search_js).group(1))
    search_urls = {row[1] for row in search_index if row[2] == 'Guide'}
    word_counts = []
    for a in articles:
        rel = '/blogs/resources/' + a['handle']
        file = site / (rel.strip('/') + '.html')
        assert file.exists(), 'Missing page ' + rel
        doc = Document(file.read_text())
        words = len(html.unescape(re.sub('<[^>]+>', ' ', a['html'])).split())
        word_counts.append(words)
        assert words >= 300, 'Insufficient article content: ' + rel
        assert doc.h1 == [a['title']], 'Incorrect H1: ' + rel
        assert doc.meta.get('description') == a['seo_description'], 'Description mismatch: ' + rel
        assert 100 <= len(a['seo_description']) <= 200, 'Description length: ' + rel
        assert doc.meta.get('og:type') == 'article', 'Missing article Open Graph type: ' + rel
        assert doc.canonical == 'https://oshascorm.org' + rel, 'Incorrect canonical: ' + rel
        assert ('noindex' in doc.meta.get('robots', '')) == preview, 'Indexing mode mismatch: ' + rel
        assert doc.canonical in sitemap, 'Missing sitemap entry: ' + rel
        assert rel in search_urls, 'Missing search entry: ' + rel
        assert base + rel in hub.links, 'Missing resource card: ' + rel
        assert len(doc.ids) == len(set(doc.ids)), 'Duplicate IDs: ' + rel
        assert len(a['related']) >= 3 and all(h in all_handles for h in a['related']), 'Invalid related guides: ' + rel
        schema = next(s for s in doc.schemas if s.get('@type') == 'BlogPosting')
        assert schema['headline'] == a['title'] and schema['author']['@type'] == 'Organization'
        assert schema['mainEntityOfPage']['@id'] == doc.canonical and schema['dateModified'] == a['date_modified']
        assert schema['datePublished'] <= schema['dateModified']
        for source in a['sources']:
            assert urlsplit(source['url']).scheme == 'https' and source['url'] in doc.links
        for link in doc.links:
            url = urlsplit(link)
            if url.scheme or url.netloc:
                continue
            if not url.path:
                if url.fragment:
                    assert unquote(url.fragment) in doc.ids, 'Missing section: ' + link
                continue
            assert url.path.startswith(base + '/'), 'Unprefixed local link: ' + link
            path = unquote(url.path[len(base):]).strip('/')
            candidates = [site / path, site / (path + '.html'), site / path / 'index.html'] if path else [site / 'index.html']
            target = next((p for p in candidates if p.is_file()), None)
            assert target, 'Broken local link: ' + link + ' in ' + rel
            if url.fragment and target.suffix == '.html':
                assert unquote(url.fragment) in Document(target.read_text()).ids, 'Broken cross-page section: ' + link
    item_list = next(s for s in hub.schemas if s.get('@type') == 'ItemList')
    assert item_list['numberOfItems'] == len(all_handles), 'Resource structured-data count mismatch'
    assert len(item_list['itemListElement']) == len(all_handles)
    assert (site / 'downloads/safety-training-matrix.csv').read_text() == (ROOT / 'scripts/content/safety-training-matrix.csv').read_text()
    faq_cats, faq_total = check_faq_pages(site, base, preview, sitemap, search_index)
    print('PASS: FAQ hub and %d FAQ pages (%d questions): anchors, answers in HTML, FAQPage data, links, search and sitemap entries checked.' % (faq_cats, faq_total))
    print('PASS: %d new guides; %d words; %d–%d words per guide; all source links, local links, headings, metadata, structured data, search and sitemap entries checked (%s).' % (
        len(articles), sum(word_counts), min(word_counts), max(word_counts), 'preview/noindex' if preview else 'production/indexable'))


def check_local_links(doc, rel, site, base):
    for link in doc.links:
        url = urlsplit(link)
        if url.scheme or url.netloc:
            continue
        if not url.path:
            if url.fragment:
                assert unquote(url.fragment) in doc.ids, 'Missing section: ' + link + ' in ' + rel
            continue
        assert url.path.startswith(base + '/'), 'Unprefixed local link: ' + link
        path = unquote(url.path[len(base):]).strip('/')
        candidates = [site / path, site / (path + '.html'), site / path / 'index.html'] if path else [site / 'index.html']
        target = next((p for p in candidates if p.is_file()), None)
        assert target, 'Broken local link: ' + link + ' in ' + rel
        if url.fragment and target.suffix == '.html':
            assert unquote(url.fragment) in Document(target.read_text()).ids, 'Broken cross-page section: ' + link + ' in ' + rel


def check_faq_pages(site, base, preview, sitemap, search_index):
    """The FAQ hub and one page per scripts/content/faqs/*.json file."""
    cats = [json.loads(f.read_text()) for f in sorted((ROOT / 'scripts/content/faqs').glob('*.json'))]
    hub_rel = '/pages/faq'
    hub = Document((site / 'pages/faq.html').read_text())
    assert hub.h1 == ['Frequently Asked Questions'], 'FAQ hub H1'
    check_local_links(hub, hub_rel, site, base)
    faq_urls = {row[1] for row in search_index if row[2] == 'FAQ'}
    total = 0
    for c in cats:
        rel = '/pages/faq/' + c['slug']
        file = site / (rel.strip('/') + '.html')
        assert file.exists(), 'Missing FAQ page ' + rel
        text = file.read_text()
        doc = Document(text)
        faqs = [f for sec in c['sections'] for f in sec['faqs']]
        total += len(faqs)
        assert doc.h1 == [c['h1']], 'Incorrect FAQ H1: ' + rel
        assert doc.meta.get('description') == c['description'], 'FAQ description mismatch: ' + rel
        assert doc.canonical == 'https://oshascorm.org' + rel and doc.canonical in sitemap, 'FAQ canonical/sitemap: ' + rel
        assert ('noindex' in doc.meta.get('robots', '')) == preview, 'Indexing mode mismatch: ' + rel
        assert len(doc.ids) == len(set(doc.ids)), 'Duplicate IDs: ' + rel
        assert base + rel in hub.links, 'FAQ hub does not link ' + rel
        schema = next(s for s in doc.schemas if s.get('@type') == 'FAQPage')
        assert [q['name'] for q in schema['mainEntity']] == [f['q'] for f in faqs], 'FAQPage questions mismatch: ' + rel
        assert any(s.get('@type') == 'BreadcrumbList' for s in doc.schemas), 'Missing BreadcrumbList: ' + rel
        for f in faqs:
            assert f['id'] in doc.ids, 'Missing question anchor #' + f['id']
            first = html.unescape(re.sub('<[^>]+>', ' ', f['answer'])).split()[:8]
            assert ' '.join(first) in re.sub(r'\s+', ' ', html.unescape(re.sub('<[^>]+>', ' ', text))), 'Answer not in page HTML: #' + f['id']
            assert rel + '#' + f['id'] in faq_urls, 'Missing FAQ search entry: #' + f['id']
        check_local_links(doc, rel, site, base)
    assert len(faq_urls) == total, 'FAQ search entries %d != questions %d' % (len(faq_urls), total)
    return len(cats), total


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site', type=Path, default=ROOT / 'docs')
    parser.add_argument('--base', default='/oshascorm.org')
    parser.add_argument('--production', action='store_true')
    args = parser.parse_args()
    check(args.site, args.base, not args.production)
