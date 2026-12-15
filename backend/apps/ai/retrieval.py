"""Small, dependency-free BM25 retrieval over knowledge articles and equipment manual chunks (the retrieval half of RAG).
Corpora here are tiny, so the index is rebuilt per query, which keeps results always in sync with the database."""
import math
import re
from collections import Counter

STOP = set('a an and are as at be but by for from has have how i if in is it its my of on or so that the their there this to was what when where which who will with you your can do does did not no yes me we our us they them these those been being am into than then too very just about'.split())
TOKEN = re.compile(r"[a-z0-9]+")


def stem(word):
    """Very light suffix stripping so 'lubricating', 'lubrication' and 'lubricated' meet. Good enough for small English corpora."""
    for suffix in ('ing', 'ion', 'ed', 'es', 's'):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            word = word[:-len(suffix)]
            break
    if len(word) > 3 and word[-1] == word[-2] and word[-1] not in 'aeiou':
        word = word[:-1]  # slipping -> slipp -> slip
    return word


def tokenize(text):
    return [stem(t) for t in TOKEN.findall((text or '').lower()) if t not in STOP and len(t) > 1]


class BM25:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.docs = [tokenize(d) for d in docs]
        self.k1, self.b = k1, b
        self.avg = (sum(len(d) for d in self.docs) / len(self.docs)) if self.docs else 0
        df = Counter()
        for d in self.docs:
            df.update(set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
        self.tf = [Counter(d) for d in self.docs]

    def scores(self, query):
        q = tokenize(query)
        out = []
        for i, d in enumerate(self.docs):
            s = 0.0
            for t in q:
                f = self.tf[i].get(t, 0)
                if not f:
                    continue
                s += self.idf.get(t, 0) * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * len(d) / (self.avg or 1)))
            out.append(s)
        return out


def top_k(query, items, text_of, k=4, min_score=0.5):
    """items: any list. text_of: function returning searchable text. Returns [(item, score)] best first, above min_score."""
    if not items:
        return []
    scores = BM25([text_of(i) for i in items]).scores(query)
    ranked = sorted(zip(items, scores), key=lambda p: -p[1])
    return [(i, round(s, 2)) for i, s in ranked[:k] if s >= min_score]


def search_articles(query, k=3):
    from .models import KnowledgeArticle
    arts = list(KnowledgeArticle.objects.filter(is_published=True))
    return top_k(query, arts, lambda a: f'{a.title} {a.title} {a.category} {a.body}', k)


def search_manuals(query, equipment_type=None, k=4):
    from .models import ManualChunk
    qs = ManualChunk.objects.select_related('document')
    if equipment_type:
        qs = qs.filter(document__equipment_type__in=[equipment_type, ''])
    chunks = list(qs[:4000])
    return top_k(query, chunks, lambda c: f'{c.document.title} {c.text}', k)


def chunk_text(text, size=900, overlap=150):
    text = re.sub(r'[ \t]+', ' ', text or '').strip()
    paras = [p.strip() for p in re.split(r'\n\s*\n', text) if p.strip()]
    chunks, cur = [], ''
    for p in paras:
        if len(cur) + len(p) + 1 <= size:
            cur = f'{cur}\n{p}'.strip()
            continue
        if cur:
            chunks.append(cur)
        while len(p) > size:
            chunks.append(p[:size])
            p = p[size - overlap:]
        cur = p
    if cur:
        chunks.append(cur)
    return chunks


def extract_text(uploaded_name, data: bytes):
    """Return (text, note). Never raises on bad files, so an upload cannot crash the server."""
    name = uploaded_name.lower()
    if name.endswith(('.txt', '.md')):
        return data.decode('utf-8', errors='replace'), ''
    try:
        import io
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        pages = [(p.extract_text() or '') for p in reader.pages[:300]]
        text = '\n\n'.join(pages)
        return text, ('' if text.strip() else 'No text could be read. This looks like a scanned PDF, upload a text version for search.')
    except Exception:
        return '', 'The PDF could not be read.'
