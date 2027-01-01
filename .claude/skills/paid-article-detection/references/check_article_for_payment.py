"""Look for signs that somebody paid for an article.

Usage: python3 -I check_article_for_payment.py URL [URL ...]
It loads each article and up to three pages of the same site that explain advertising or guest posts.
Verdicts, strongest first: DECLARED PAID, PAID LINKS, SELLER'S OWN PAGE, INDIRECT TIE, EARNS FROM LINKS, SIGNS ONLY,
NO SIGN FOUND, NOT READABLE.
"NO SIGN FOUND" never proves that nobody paid: payment without a label is hidden on purpose.
Exit code 0 when no article shows a sign, 1 when one does, 2 when a page could not be read.
"""

import re
import ssl
import sys
import urllib.error
import urllib.parse
import urllib.request
from collections import Counter
from dataclasses import dataclass, field
from html.parser import HTMLParser
from pathlib import Path

TIMEOUT_SECONDS = 20
SYSTEM_CERTIFICATES = Path("/etc/ssl/cert.pem")
MIN_ARTICLE_WORDS = 120
MAX_LABEL_WORDS = 14
MAX_SITE_PAGES = 3
MIN_NAME_LETTERS = 4
VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "track", "wbr"}
SKIPPED = {"script", "style", "template", "noscript", "svg", "nav", "footer", "aside", "form", "button", "select"}
BLOCKS = {
    "p",
    "div",
    "section",
    "article",
    "main",
    "header",
    "li",
    "ul",
    "ol",
    "h1",
    "h2",
    "h3",
    "h4",
    "br",
    "td",
    "figure",
}

# A label opens a short block of text. English, German, French, Spanish, Italian, Dutch, Polish.
LABEL = re.compile(
    r"^\W*(?:(?:paid|sponsored|promoted|branded|partner)\s+(?:post|content|article|feature|story|program|partnership)"
    r"|sponsored(?:\s+by\b.*|\W*$|\s*:.*)|paid\s+for\s+by\b|advertis(?:ement\s+feature|er\s+content)|advertorial"
    r"|gesponsert|bezahlter?\s+(?:beitrag|inhalt|artikel)"
    r"|contenu\s+sponsoris|article\s+sponsoris|publi-?r[ée]portage|publi-?communiqu"
    r"|contenido\s+(?:patrocinado|de\s+marca)|art[íi]culo\s+patrocinado|publirreportaje|patrocinado\s+por"
    r"|contenuto\s+sponsorizzato|articolo\s+sponsorizzato|gesponsorde?\b|betaalde\s+(?:content|samenwerking)"
    r"|(?:artyku[łl]|materia[łl]|tekst|wpis)\s+(?:sponsorowany|promocyjny|partnera|partnerski|reklamowy)"
    r"|lokowanie\s+produktu|product\s+placement|produktplatzierung|(?:p[łl]atna\s+)?wsp[óo][łl]praca\s+(?:reklamowa|p[łl]atna))",
    re.IGNORECASE,
)
# A sentence anywhere in the article that says who paid.
STATEMENT = re.compile(
    r"(?:this|the)\s+(?:article|post|content|story|feature|review|video|piece)\s+(?:is|was|has\s+been)\s+"
    r"(?:\w+\s+){0,3}?(?:sponsored|paid\s+for|commissioned|funded|produced\s+in\s+(?:partnership|association)|brought\s+to\s+you)"
    r"|(?:sponsored|commissioned|paid\s+for)\s+(?:post|article|content|feature)\s+(?:by|from|for)\s+[A-Z]"
    r"|(?:artyku[łl]|materia[łl]|tekst)\s+(?:powsta[łl]|zosta[łl]\s+\w+)\s+we\s+wsp[óo][łl]pracy"
    r"|(?:in\s+)?(?:bezahlter|entgeltlicher)\s+(?:kooperation|zusammenarbeit)",
    re.IGNORECASE,
)
# Something of value went to the author or the publisher, but not as a price for the article.
INDIRECT = {
    "a company ordered the study": r"commissioned\s+(?:a\s+)?(?:study|survey|research|report)|(?:study|survey|research|report|poll)\s+(?:was\s+)?"
    r"(?:commissioned|sponsored|funded|paid\s+for)\s+by|conducted\s+(?:by\s+[\w\s]{2,40}\s+)?on\s+behalf\s+of|badani\w+\s+(?:na\s+zlecenie|zlecon)",
    "free product, trip, or access": r"(?:provided|sent|supplied|loaned|lent|gave|gifted)\s+(?:us|me|to\s+us|tom'?s|the\s+author)\s+(?:with\s+)?(?:an?\s+|the\s+)?"
    r"(?:\w+\s+){0,3}?(?:free|unit|sample|device|licen[sc]e|copy|loan|review)|review\s+(?:unit|sample)s?\s+(?:was|were)?\s*(?:provided|supplied|sent)"
    r"|(?:travel|flights?|hotel|accommodation)[\w\s,]{0,40}(?:paid\s+for|covered|provided)\s+by|as\s+a\s+guest\s+of|press\s+trip",
    "the author or publisher states an interest": r"^\W*(?:full\s+)?(?:disclosure|disclaimer|conflicts?\s+of\s+interest|competing\s+interests?)\b\W"
    r"|the\s+author\s+(?:is\s+(?:an?\s+)?(?:employee|investor|advis|consultant|founder)|works\s+(?:for|at)|holds|owns|has\s+invested)"
    r"|(?:our|site'?s|publication'?s)\s+(?:parent\s+company|owner|investors?|sister\s+company)|(?:is|are)\s+an?\s+investor\s+in\s+(?:this|our)",
    "paid membership or partner programme": r"(?:councils?|executive\s+board|leadership\s+network)\s+is\s+(?:an?|the)\s+[\w\s,-]{0,40}(?:invitation|fee|member|community|network)"
    r"|fee-based|(?:official|strategic|media|content|knowledge|certified|gold|platinum)\s+partner\s+(?:of|to)\s+[A-Z]"
    r"|in\s+(?:partnership|collaboration|cooperation|association)\s+with\s+[A-Z][\w.&-]+\s*\W?$",
}
PAID_ADDRESS = re.compile(
    r"/(?:sponsored|partner-?content|paid-?(?:post|content|program)|brand-?(?:voice|studio|content)|advertorials?|sponsor-content"
    r"|advertisement-features?|artykul-sponsorowany|material-(?:sponsorowany|partnera))(?=[/-]|$)",
    re.IGNORECASE,
)
AFFILIATE_TEXT = re.compile(
    r"affiliate\s+(?:commission|link|partner|program)|earn\s+(?:us\s+)?(?:an?\s+)?(?:\w+\s+)?commission|links?\s+afiliacyjn|linki?\s+partnersk"
    r"|affiliate-?links?|provision\s+(?:vom|erh)|erhalt\w*\s+\w*\s*provision|liens?\s+affili|enlaces?\s+de\s+afiliad",
    re.IGNORECASE,
)
AFFILIATE_ADDRESS = re.compile(
    r"//(?:[\w-]+\.)*(?:awin1\.com|shareasale\.com|anrdoezrs\.net|dpbolvw\.net|jdoqocy\.com|tkqlhce\.com|kqzyfj\.com"
    r"|linksynergy\.com|partnerstack\.com|pxf\.io|sjv\.io|skimresources\.com|viglink\.com|tradedoubler\.com|amzn\.to|ceneo\.pl/.*#pid)"
    r"|[?&](?:tag=[\w-]+-2\d\b|aff(?:iliate)?(?:_?id)?=|utm_medium=affiliate|irclickid=)",
    re.IGNORECASE,
)
SALES_PAGE = re.compile(
    r"write\s+for\s+us|guest\s+post|advertis|sponsor|media\s+kit|submit\s+(?:a\s+)?(?:post|article|press)|reklama|współpraca|mediadaten",
    re.IGNORECASE,
)
SELLS_ARTICLES = re.compile(
    r"sponsored\s+(?:post|article|content|stor|review)|paid\s+(?:guest\s+)?(?:post|article)|guest\s+post(?:s|ing)?\b|advertorial|branded\s+content"
    r"|press\s+release\s+(?:distribution|publi)|partner\s+content|native\s+(?:ad|content)|(?:artyku[łl]\w*|materia[łl]\w*)\s+sponsorowan|gesponserte",
    re.IGNORECASE,
)
SELLER_ACTION = re.compile(
    r"^(?:start\s+(?:a\s+|your\s+)?(?:free\s+)?trial|try\s+(?:it\s+)?(?:for\s+)?free|(?:book|request|get|schedule)\s+a\s+demo|see\s+pricing|pricing"
    r"|get\s+started(?:\s+(?:for\s+)?free)?|sign\s+up\s+(?:for\s+)?free|contact\s+sales|talk\s+to\s+sales|plans?\s+(?:&|and)\s+pricing|cennik)$",
    re.IGNORECASE,
)


@dataclass
class Link:
    address: str
    rel: str
    in_article: bool
    text: str = ""


@dataclass
class Article:
    title: str = ""
    heading: str = ""
    blocks: list[tuple[str, bool]] = field(default_factory=list)  # the text, and if all of it is a link
    boxes: list[str] = field(default_factory=list)  # text in side boxes and footers, where notices often stand
    links: list[Link] = field(default_factory=list)
    types: str = ""


class ArticleReader(HTMLParser):
    """Split a page into blocks of text and links, without menus, footers, and side boxes."""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.article = Article()
        self._stack: list[str] = []
        self._text: list[tuple[str, bool]] = []
        self._box: list[str] = []
        self._link: Link | None = None
        self._json = False
        self._heading_seen = False

    def _outside(self) -> bool:
        return any(tag in SKIPPED for tag in self._stack)

    def _close_block(self) -> None:
        box = " ".join("".join(self._box).split())
        if box:
            self.article.boxes.append(box)
        self._box = []
        text = " ".join("".join(part for part, _ in self._text).split())
        if text:
            if "h1" in self._stack and not self.article.heading:
                self.article.heading = text
            self.article.blocks.append((text, all(linked for part, linked in self._text if part.strip())))
        self._text = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        values = {name: value or "" for name, value in attrs}
        if tag in BLOCKS:
            self._close_block()
        if tag == "a" and values.get("href"):
            inside = self._heading_seen and not self._outside()
            self._link = Link(values["href"], values.get("rel", "").lower(), inside)
            self.article.links.append(self._link)
        if tag == "script" and "ld+json" in values.get("type", ""):
            self._json = True
        if tag == "h1":
            self._heading_seen = True
        if tag not in VOID:
            self._stack.append(tag)

    def handle_endtag(self, tag: str) -> None:
        if tag in BLOCKS:
            self._close_block()
        if tag == "a":
            self._link = None
        if tag == "script":
            self._json = False
        if tag in self._stack:
            while self._stack.pop() != tag:
                pass

    def handle_data(self, data: str) -> None:
        if self._json:
            self.article.types += data
        if self._link is not None:
            self._link.text += data
        if self._stack and self._stack[-1] == "title" and "svg" not in self._stack:
            self.article.title += data
        elif not self._outside():
            self._text.append((data, self._link is not None))
        elif "aside" in self._stack and not {"script", "style", "nav"} & set(self._stack):
            self._box.append(data)


def read_article(body: str) -> Article:
    reader = ArticleReader()
    reader.feed(body)
    reader._close_block()
    return reader.article


def find_host(address: str) -> str:
    """Return the last two parts of the host, or three for endings such as co.uk."""
    parts = (urllib.parse.urlsplit(address).hostname or "").split(".")
    size = 3 if len(parts) > 2 and len(parts[-1]) == 2 and len(parts[-2]) <= 3 else 2
    return ".".join(parts[-size:])


def find_declared(url: str, article: Article) -> list[str]:
    """Find a label or a sentence that says that somebody paid."""
    found = []
    if PAID_ADDRESS.search(urllib.parse.urlsplit(url).path):
        found.append("the address names a section for paid content")
    if "AdvertiserContentArticle" in article.types:
        found.append("the page's data has the type AdvertiserContentArticle")
    if LABEL.search(article.title):
        found.append(f"label in the title: {article.title.strip()[:90]}")
    for text, linked in article.blocks:
        if not linked and len(text.split()) <= MAX_LABEL_WORDS and LABEL.search(text):
            found.append(f"label: {text[:90]}")
        elif match := STATEMENT.search(text):
            found.append(f"statement: {text[max(0, match.start() - 30) : match.end() + 60]}")
    return found[:4]


def find_indirect(article: Article) -> list[str]:
    """Find a statement about something of value other than a price for the article."""
    texts = [text for text, linked in article.blocks if not linked] + article.boxes
    found = []
    for name, words in INDIRECT.items():
        pattern = re.compile(words, re.IGNORECASE)
        for text in texts:
            if match := pattern.search(text):
                found.append(f"{name}: {text[max(0, match.start() - 60) : match.end() + 90]}")
                break
    return found


def find_outside_links(url: str, article: Article) -> list[Link]:
    own = find_host(url)
    return [link for link in article.links if link.in_article and find_host(link.address) not in {"", own}]


def find_link_income(url: str, article: Article) -> list[str]:
    """Find links that pay the publisher when a reader buys."""
    texts = [text for text, _ in article.blocks] + article.boxes
    found = [f"statement: {text[:110]}" for text in texts if AFFILIATE_TEXT.search(text)][:1]
    tracked = [link for link in find_outside_links(url, article) if AFFILIATE_ADDRESS.search(link.address)]
    return found + ([f"{len(tracked)} links with an affiliate address"] if tracked else [])


def find_paid_links(url: str, article: Article) -> list[str]:
    """List the hosts behind links that the publisher itself marked as paid."""
    marked = [link for link in find_outside_links(url, article) if "sponsored" in link.rel]
    hosts = ", ".join(sorted({find_host(link.address) for link in marked})[:4])
    return [f'{len(marked)} links marked rel="sponsored", to {hosts}'] if marked else []


def find_signs(url: str, article: Article) -> list[str]:
    """Find a pattern that often goes with payment and proves nothing alone."""
    title = article.heading.lower().replace(" ", "")
    hosts = Counter(
        find_host(link.address) for link in find_outside_links(url, article) if link.address.startswith("http")
    )
    return [
        f"the title names {host}, and the article links to it {count} times"
        for host, count in hosts.items()
        if len(name := host.split(".")[0]) >= MIN_NAME_LETTERS
        and name in title
        and not host.endswith((".gov", ".edu", ".org"))
    ]


def find_seller(article: Article) -> list[str]:
    """Find buttons that sell the publisher's own product."""
    texts = {" ".join(link.text.split()) for link in article.links}
    return sorted(text for text in texts if SELLER_ACTION.match(text))[:3]


def trust_certificates() -> ssl.SSLContext:
    """Use the system's certificate file where Python was installed without one."""
    context = ssl.create_default_context()
    if not context.cert_store_stats()["x509_ca"] and SYSTEM_CERTIFICATES.exists():
        context.load_verify_locations(SYSTEM_CERTIFICATES)
    return context


def fetch(url: str) -> tuple[str, str]:
    request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (compatible; article-check)"})
    with urllib.request.urlopen(request, timeout=TIMEOUT_SECONDS, context=trust_certificates()) as answer:
        return answer.url, answer.read().decode("utf-8", "replace")


def find_site_offers(url: str, article: Article) -> list[str]:
    """Read the site's pages about advertising, and say if they sell articles."""
    pages = {
        urllib.parse.urljoin(url, link.address).split("#")[0]
        for link in article.links
        if SALES_PAGE.search(link.text) and len(link.text.split()) <= 5
    }
    found = []
    for page in sorted(page for page in pages if page.startswith("http") and find_host(page) == find_host(url))[
        :MAX_SITE_PAGES
    ]:
        try:
            _, body = fetch(page)
        except (urllib.error.URLError, TimeoutError):
            continue
        for text, linked in read_article(body).blocks:
            if not linked and (match := SELLS_ARTICLES.search(text)):
                found.append(f"the site offers it on {page}: {text[max(0, match.start() - 40) : match.end() + 60]}")
                break
    return found


def judge_article(url: str, body: str, *, read_site: bool = True) -> tuple[str, list[str]]:
    """Return the verdict and its reasons."""
    article = read_article(body)
    declared = find_declared(url, article)
    if declared:
        return "DECLARED PAID", declared
    if sum(len(text.split()) for text, linked in article.blocks if not linked) < MIN_ARTICLE_WORDS:
        return "NOT READABLE", ["too little text without JavaScript; open the page in a browser"]
    income, paid_links, indirect = find_link_income(url, article), find_paid_links(url, article), find_indirect(article)
    signs = find_signs(url, article) + (find_site_offers(url, article) if read_site else [])
    seller = find_seller(article)
    if seller:
        seller = [f"the site sells its own product: {', '.join(seller)}"]
    if income:
        income, paid_links = income + paid_links, []
    order = [
        ("PAID LINKS", paid_links),
        ("SELLER'S OWN PAGE", seller),
        ("INDIRECT TIE", indirect),
        ("EARNS FROM LINKS", income),
        ("SIGNS ONLY", signs),
    ]
    verdict = next((name for name, reasons in order if reasons), "NO SIGN FOUND")
    return verdict, [reason for _, reasons in order for reason in reasons] or ["this does not prove that nobody paid"]


def main(urls: list[str]) -> int:
    if not urls or not all(url.startswith(("http://", "https://")) for url in urls):
        print(__doc__, file=sys.stderr)
        return 2
    code = 0
    for url in urls:
        try:
            final_url, body = fetch(url)
            verdict, reasons = judge_article(final_url, body)
        except (urllib.error.URLError, TimeoutError) as error:
            verdict, reasons = "NOT READABLE", [str(error)]
        print(f"{verdict}  {url}")
        for reason in reasons:
            print(f"  - {reason}")
        code = max(code, {"NO SIGN FOUND": 0, "NOT READABLE": 2}.get(verdict, 1))
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
