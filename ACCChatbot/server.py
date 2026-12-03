"""ACC knowledge search with optional LLM chat completion via API subscription."""
import html
import json
import math
import difflib
import os
import re
import threading
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor, as_completed
import urllib.error
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).parent
SITE_ROOT = ROOT.parent  # ACCACH directory: serves the main index.html and widgets
# Legacy crawl output; the chatbot never reads this file for answers.
DATA = ROOT / "knowledge.json"
WEBSITE_DATA = ROOT / "website_knowledge.json"
INTENTS_DATA = ROOT / "chat_intents.json"
POLICY_DATA = ROOT / "knowledge_policy.json"
SITE = "https://accabuyog.com/home/"

# --- LLM provider configuration (use your API subscription) ---
LLM_PROVIDER = os.environ.get("LLM_PROVIDER", "iprog").strip().lower()
LLM_API_KEY = (os.environ.get("LLM_API_KEY") or os.environ.get("IPROG_API_KEY") or "").strip()
LLM_MODEL = os.environ.get("LLM_MODEL", "").strip()
LLM_BASE_URL = os.environ.get("LLM_BASE_URL", "").strip()
IPROG_CHAT_URL = os.environ.get("IPROG_CHAT_URL", "https://www.iprogai.com/api/v1/chat")

import re as _re

def _extract_two_numbers(text):
    """Find the first two numbers in the text."""
    nums = _re.findall(r"-?\d+(?:\.\d+)?", text)
    if len(nums) >= 2:
        return float(nums[0]), float(nums[1])
    return None

def _math_reply(question):
    """Handle simple two-number addition requests."""
    lowered = question.lower()
    math_triggers = ("add", "plus", "sum", "total", "calculate", "+", "combine")
    if not any(t in lowered for t in math_triggers):
        return None
    pair = _extract_two_numbers(question)
    if not pair:
        return None
    a, b = pair
    result = a + b
    # Format nicely: drop .0 for whole numbers
    a_str = str(int(a)) if a == int(a) else str(a)
    b_str = str(int(b)) if b == int(b) else str(b)
    r_str = str(int(result)) if result == int(result) else str(result)
    return f"The sum of {a_str} and {b_str} is {r_str}."

STAFF_MAP = {
    "lemuel gin k traya": "Certainly, Hon. Lemuel Gin K. Traya is the Executive Chairman of the Board of Trustees and Municipal Mayor.",
    "lemuel gin traya": "Certainly, Hon. Lemuel Gin K. Traya is the Executive Chairman of the Board of Trustees and Municipal Mayor.",
    "lemuel traya": "Certainly, Hon. Lemuel Gin K. Traya is the Executive Chairman of the Board of Trustees and Municipal Mayor.",
    "executive chairman": "Certainly, Hon. Lemuel Gin K. Traya is the Executive Chairman of the Board of Trustees and Municipal Mayor.",
    "municipal mayor": "Certainly, Hon. Lemuel Gin K. Traya is the Executive Chairman of the Board of Trustees and Municipal Mayor.",
    "clemelle l montallana": "Certainly, Clemelle L. Montallana, D.M., CESE is the College President.",
    "clemelle montallana": "Certainly, Clemelle L. Montallana, D.M., CESE is the College President.",
    "college president": "Certainly, Clemelle L. Montallana, D.M., CESE is the College President.",
    "asuncion m villote": "Certainly, Asuncion M. Villote, D.M. is the Executive Vice President.",
    "asuncion villote": "Certainly, Asuncion M. Villote, D.M. is the Executive Vice President.",
    "sheila v posas": "Certainly, Sheila V. Posas, MAED is the Vice President for Administration and Finance.",
    "sheila posas": "Certainly, Sheila V. Posas, MAED is the Vice President for Administration and Finance.",
    "edita d vale": "Certainly, Edita D. Vale, Ed. D is the Vice President for Academic Affairs.",
    "edita vale": "Certainly, Edita D. Vale, Ed. D is the Vice President for Academic Affairs.",
    "domer p regis": "Certainly, Domer P. Regis, Ph.D is the Dean of the College of Arts, Science, and Education.",
    "domer regis": "Certainly, Domer P. Regis, Ph.D is the Dean of the College of Arts, Science, and Education.",
    "eduardo d raquel": "Certainly, Eduardo D. Raquel, Sr., JD is the Dean of the College of Criminal Justice Education.",
    "eduardo raquel": "Certainly, Eduardo D. Raquel, Sr., JD is the Dean of the College of Criminal Justice Education.",
    "teofilo o montallana": "Certainly, Teofilo O. Montallana, DM is the Dean of the College of Hospitality Management and Entrepreneurship.",
    "teofilo montallana": "Certainly, Teofilo O. Montallana, DM is the Dean of the College of Hospitality Management and Entrepreneurship.",
    "elizabeth m sebios": "Certainly, Elizabeth M. Sebios, MSIT is the Head of the Department of Information Technology Education.",
    "elizabeth sebios": "Certainly, Elizabeth M. Sebios, MSIT is the Head of the Department of Information Technology Education.",
    "marlisa b riños": "Certainly, Marlisa B. Riños is the School Registrar.",
    "marlisa riños": "Certainly, Marlisa B. Riños is the School Registrar.",
    "marlisa rinos": "Certainly, Marlisa B. Riños is the School Registrar.",
    "marlisa": "Certainly, Marlisa B. Riños is the School Registrar.",
    "allen glen c matanda": "Certainly, Allen Glen C. Matanda is the Program Head of BS Entrepreneurship.",
    "allen matanda": "Certainly, Allen Glen C. Matanda is the Program Head of BS Entrepreneurship.",
    "john paul c tupas": "Certainly, John Paul C. Tupas is the Program Head of BS Hospitality Management.",
    "john paul tupas": "Certainly, John Paul C. Tupas is the Program Head of BS Hospitality Management.",
    "annabelle dela rama": "Certainly, Annabelle Dela Rama, MAIS is the Program Head of Bachelor of Secondary Education.",
    "annabelle": "Certainly, Annabelle Dela Rama, MAIS is the Program Head of Bachelor of Secondary Education.",
    "joel d comaling": "Certainly, Joel D. Comaling, Dev, Ed. D is the Program Head of Bachelor of Elementary Education.",
    "joel comaling": "Certainly, Joel D. Comaling, Dev, Ed. D is the Program Head of Bachelor of Elementary Education.",
    "christopher p gallos": "Certainly, Christopher P. Gallos is the Director of the Office of Student Affairs and Services (OSAS).",
    "christopher gallos": "Certainly, Christopher P. Gallos is the Director of the Office of Student Affairs and Services (OSAS).",
    "marian joy c brillo": "Certainly, Marian Joy C. Brillo is the School Nurse and Assistant OSA Director.",
    "marian joy brillo": "Certainly, Marian Joy C. Brillo is the School Nurse and Assistant OSA Director.",
    "juancho c tesado": "Certainly, Engr. Juancho C. Tesado is the Director of Research and Development.",
    "juancho tesado": "Certainly, Engr. Juancho C. Tesado is the Director of Research and Development.",
    "alwin john c matanda": "Certainly, Alwin John C. Matanda is the Coordinator of Scholarship and Financial Assistance Services.",
    "alwin john matanda": "Certainly, Alwin John C. Matanda is the Coordinator of Scholarship and Financial Assistance Services.",
    "mary jill l arias": "Certainly, Mary Jill L. Arias is the Coordinator of TesDa/Tech. Voc.",
    "mary jill arias": "Certainly, Mary Jill L. Arias is the Coordinator of TesDa/Tech. Voc.",
    "junielito r espanto": "Certainly, Junielito R. Espanto is the Director of the Gender and Development Unit.",
    "junielito espanto": "Certainly, Junielito R. Espanto is the Director of the Gender and Development Unit.",
    "irene a belleza": "Certainly, Irene A. Belleza is the Coordinator of Community Extension Services.",
    "irene belleza": "Certainly, Irene A. Belleza is the Coordinator of Community Extension Services.",
    "fhaila donn c soniedo": "Certainly, Fhaila Donn C. Soniedo is the Coordinator of Sports and Athletics.",
    "fhaila donn soniedo": "Certainly, Fhaila Donn C. Soniedo is the Coordinator of Sports and Athletics.",
    "julie g silvano": "Certainly, Julie G. Silvano is the Coordinator of the Socio-Cultural Unit.",
    "julie silvano": "Certainly, Julie G. Silvano is the Coordinator of the Socio-Cultural Unit.",
    "alvin v advincula": "Certainly, Alvin V. Advincula is the Coordinator of Student Publication.",
    "alvin advincula": "Certainly, Alvin V. Advincula is the Coordinator of Student Publication.",
    "franco b salamanca": "Certainly, Franco B. Salamanca is the Coordinator of Alumni Relations and Job Placement Officer of Abuyog Community College.",
    "franco salamanca": "Certainly, Franco B. Salamanca is the Coordinator of Alumni Relations and Job Placement Officer of Abuyog Community College.",
    "franco": "Certainly, Franco B. Salamanca is the Coordinator of Alumni Relations and Job Placement Officer of Abuyog Community College.",
    "ronalee r pedere": "Certainly, Dr. Ronalee Pedere is the Dean of the College of Criminal Justice Education.",
    "dr ronalee pedere": "Certainly, Dr. Ronalee Pedere is the Dean of the College of Criminal Justice Education.",
    "ronalee pedere": "Certainly, Dr. Ronalee Pedere is the Dean of the College of Criminal Justice Education.",
    "neri joy g elic": "Certainly, Neri Joy G. Elic is the College Librarian II.",
    "neri joy elic": "Certainly, Neri Joy G. Elic is the College Librarian II.",
    "janin a robin": "Certainly, Janin A. Robin is the College Librarian I.",
    "janin robin": "Certainly, Janin A. Robin is the College Librarian I.",
    "luzviminda a villote": "Certainly, Luzviminda A. Villote is the Finance Officer.",
    "luzviminda villote": "Certainly, Luzviminda A. Villote is the Finance Officer.",
    "ma aiza c traya": "Certainly, Ma. Aiza C. Traya is the Admission and Registration Officer.",
    "ma aiza traya": "Certainly, Ma. Aiza C. Traya is the Admission and Registration Officer.",
    "gerry s gohil jr": "Certainly, Gerry S. Gohil, Jr. is the Coordinator of UniFAST.",
    "gerry s gohil": "Certainly, Gerry S. Gohil, Jr. is the Coordinator of UniFAST.",
    "gerry gohil jr": "Certainly, Gerry S. Gohil, Jr. is the Coordinator of UniFAST.",
    "gerry gohil": "Certainly, Gerry S. Gohil, Jr. is the Coordinator of UniFAST.",
    "gerry": "Certainly, Gerry S. Gohil, Jr. is the Coordinator of UniFAST.",
    "mark s simborio": "Certainly, Mark S. Simborio is the Coordinator of Management Information System (MIS).",
    "mark simborio": "Certainly, Mark S. Simborio is the Coordinator of Management Information System (MIS).",
    "mark i castanas": "Certainly, Mark I. Castañas is the Coordinator of the School Disaster Risk Management Office.",
    "mark castanas": "Certainly, Mark I. Castañas is the Coordinator of the School Disaster Risk Management Office.",
    "reyna v turado": "Certainly, Reyna V. Turado is the Head of the Student Evaluation Unit.",
    "reyna turado": "Certainly, Reyna V. Turado is the Head of the Student Evaluation Unit.",
    "elaine t de paz": "Certainly, Elaine T. De Paz is an Administrative Staff member.",
    "elaine de paz": "Certainly, Elaine T. De Paz is an Administrative Staff member.",
    "johnny m pacia": "Certainly, Johnny M. Pacia is the Maintenance Officer.",
    "johnny pacia": "Certainly, Johnny M. Pacia is the Maintenance Officer.",
    "diosdado c traya": "Certainly, Diosdado C. Traya is the Liaison Officer.",
    "diosdado traya": "Certainly, Diosdado C. Traya is the Liaison Officer.",
    "angelo c erne": "Certainly, Angelo C. Erne is an Administrative Staff member.",
    "angelo erne": "Certainly, Angelo C. Erne is an Administrative Staff member.",
    "jabar m caballes": "Certainly, Jabar M. Caballes is a Staff member of MIS.",
    "jabar caballes": "Certainly, Jabar M. Caballes is a Staff member of MIS.",
    "ma karen v almaden": "Certainly, Ma. Karen V. Almaden is an Administrative Staff member and Library Assistant.",
    "ma karen almaden": "Certainly, Ma. Karen V. Almaden is an Administrative Staff member and Library Assistant.",
    "cindy e simborio": "Certainly, Cindy E. Simborio is the Finance Officer.",
    "cindy simborio": "Certainly, Cindy E. Simborio is the Finance Officer.",
    "alicia a requioma": "Certainly, Alicia A. Requioma is a Staff member of Maintenance.",
    "alicia requioma": "Certainly, Alicia A. Requioma is a Staff member of Maintenance.",
    "oliver lucion": "Certainly, Oliver Lucion is a Staff member of UniFAST.",
    "arnel c bulan": "Certainly, Arnel C. Bulan is a Staff member of Maintenance.",
    "arnel bulan": "Certainly, Arnel C. Bulan is a Staff member of Maintenance.",
}

def conversation_reply(question):
    """Return a brief canned reply for social chat; factual questions use retrieval."""
    math_result = _math_reply(question)
    if math_result:
        return math_result
    # Hardcoded staff lookup — takes priority over JSON file
    normalized = " ".join(re.findall(r"[a-z0-9]+", question.lower()))
    for key, response in STAFF_MAP.items():
        if key in normalized:
            return response
    try:
        intents = json.loads(INTENTS_DATA.read_text(encoding="utf-8")).get("intents", [])
    except (OSError, json.JSONDecodeError):
        intents = []
    for intent in intents:
        for pattern in intent.get("patterns", []):
            candidate = " ".join(re.findall(r"[a-z0-9]+", pattern.lower()))
            if not candidate:
                continue
            # Short patterns (1-2 words) must match exactly; longer patterns can match as substring
            if normalized == candidate or (len(candidate.split()) >= 3 and candidate in normalized):
                responses = intent.get("responses", [])
                if responses:
                    return responses[0]
    # Confidential keyword check — catch API key / secret requests regardless of phrasing
    if any(w in normalized for w in ("api key", "secret key", "secret", "confidential", "iprog api key", "ai model", "llm key", "ai server", "iprog ai", "third-party", "ai model provider", "server details", "provider details", "ai provider", "iprog provider", "iprog", "iprog ai assistant", "iprog ai model", "iprog server", "what is iprog", "who is iprog")):
        return "I'm sorry, I cannot share that information. Please contact the developer or the programmer."
    return None

def missing_detail_answer(question):
    """Name the responsible office when the local ACC knowledge has no answer."""
    text = question.lower()
    if any(word in text for word in ("scholarship", "financial aid", "financial assistance")):
        office = "Scholarship and Financial Assistance Office"
    elif any(word in text for word in ("fee", "fees", "tuition", "payment", "cost")):
        office = "Finance Office"
    elif any(word in text for word in ("library", "book loan", "fine", "librarian")):
        office = "College Librarian"
    elif any(word in text for word in ("clinic", "medical", "health", "dental", "physician")):
        office = "School Clinic"
    elif any(word in text for word in ("calendar", "date", "semester", "exam schedule", "deadline")):
        office = "Registrar or class coordinator"
    elif any(word in text for word in ("board of trustees", "trustee")):
        office = "College President’s Office"
    elif any(word in text for word in ("organizational chart", "reporting line", "osa", "osas")):
        office = "Office of Student Affairs and Services (OSAS)"
    elif any(word in text for word in ("staff", "who is", "director", "dean", "registrar")):
        office = "OSAS or the relevant office"
    elif any(word in text for word in ("admission", "transferee", "freshman", "enrollment", "document", "requirement", "course", "program", "degree", "slot")):
        office = "Registrar or Admission Office"
    elif any(word in text for word in ("vision", "mission", "values", "goal", "history", "founded", "address", "seal")):
        office = "College President’s Office or the official ACC website"
    else:
        office = "the relevant ACC office"
    return f"That detail isn't specified in this ACC KB. Please ask the {office}."

def fetch(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36"})
    with urllib.request.urlopen(req, timeout=timeout) as response:
        return response.read().decode("utf-8", "replace")

def clean_html(source):
    source = re.sub(r"(?is)<(script|style|nav|footer|header|noscript|svg).*?>.*?</\1>", " ", source)
    source = re.sub(r"(?i)<br\s*/?>|</(p|div|li|h[1-6]|tr|section|article)>", "\n", source)
    source = re.sub(r"<[^>]+>", " ", source)
    source = html.unescape(source)
    return re.sub(r"[ \t\r\f\v]+", " ", re.sub(r"\n\s*\n+", "\n", source)).strip()

def crawl():
    """Discover the site's public pages through sitemaps and same-site links."""
    host = urllib.parse.urlparse(SITE).netloc
    queue = [SITE, SITE + "sitemap.xml", "https://accabuyog.com/sitemap_index.xml", SITE + "wp-sitemap.xml"]
    max_urls = max(1, int(os.environ.get("CRAWL_MAX_URLS", "500")))
    workers = max(1, min(16, int(os.environ.get("CRAWL_WORKERS", "8"))))
    seen, pages = set(), []

    def fetch_page(url):
        try:
            raw = fetch(url)
        except Exception:
            return url, None, None
        if "<urlset" in raw or "<sitemapindex" in raw:
            return url, "sitemap", re.findall(r"<loc>(.*?)</loc>", raw, re.I)
        if not re.search(r"<html|<body", raw, re.I):
            return url, None, None
        title_match = re.search(r"<title[^>]*>(.*?)</title>", raw, re.I | re.S)
        title = clean_html(title_match.group(1)) if title_match else url
        text = re.sub(r"\n{3,}", "\n\n", clean_html(raw))
        links = []
        for href in re.findall(r'''href=["']([^"']+)["']''', raw, re.I):
            link = urllib.parse.urljoin(url, html.unescape(href)).split("#")[0]
            parsed = urllib.parse.urlparse(link)
            if parsed.netloc == host and parsed.path.startswith("/home/") and not re.search(r"\.(jpg|jpeg|png|gif|pdf|zip|docx?|xlsx?|pptx?)(\?|$)", parsed.path, re.I):
                links.append(link)
        page = {"url": url, "title": title, "text": text} if len(text) > 100 else None
        return url, "page", (page, links)

    with ThreadPoolExecutor(max_workers=workers) as pool:
        while queue and len(seen) < max_urls:
            batch = []
            while queue and len(batch) < workers and len(seen) < max_urls:
                url = queue.pop(0).split("#")[0]
                if url in seen or urllib.parse.urlparse(url).netloc != host:
                    continue
                seen.add(url)
                batch.append(url)
            if not batch:
                continue
            for future in as_completed([pool.submit(fetch_page, url) for url in batch]):
                url, kind, result = future.result()
                if kind == "sitemap":
                    queue.extend(loc.strip() for loc in result if loc.strip())
                elif kind == "page":
                    page, links = result
                    if page:
                        pages.append(page)
                    queue.extend(link for link in links if link not in seen)
            print(f"Crawl progress: fetched {len(seen)} URLs, found {len(pages)} pages; {len(queue)} queued.", flush=True)
    if not pages:
        raise RuntimeError("Could not retrieve ACC pages. Check your internet connection and retry.")
    # Split long articles into overlapping passages for useful retrieval.
    docs = []
    for page in pages:
        paragraphs = [p.strip() for p in page["text"].splitlines() if len(p.strip()) > 35]
        chunk, size = [], 0
        for para in paragraphs:
            if size + len(para) > 1100 and chunk:
                docs.append({"url": page["url"], "title": page["title"], "text": "\n".join(chunk)})
                chunk, size = chunk[-1:], len(chunk[-1]) if chunk else 0
            chunk.append(para); size += len(para)
        if chunk:
            docs.append({"url": page["url"], "title": page["title"], "text": "\n".join(chunk)})
    DATA.write_text(json.dumps(docs, ensure_ascii=False, indent=2), encoding="utf-8")
    return len(pages), len(docs)

STOP_WORDS = {
    "a", "about", "above", "after", "again", "all", "also", "am", "an", "and", "any", "are", "as", "at", "be", "because", "been", "before", "being", "below", "between", "both", "but", "by", "can", "could", "did", "do", "does", "doing", "down", "during", "each", "few", "for", "from", "further", "had", "has", "have", "having", "he", "her", "here", "hers", "him", "his", "how", "i", "if", "in", "into", "is", "it", "its", "itself", "just", "me", "more", "most", "my", "no", "nor", "not", "of", "off", "on", "once", "only", "or", "other", "our", "ours", "out", "over", "own", "same", "she", "should", "so", "some", "such", "than", "that", "the", "their", "theirs", "them", "then", "there", "these", "they", "this", "those", "through", "to", "too", "under", "until", "up", "very", "was", "we", "were", "what", "when", "where", "which", "while", "who", "whom", "why", "will", "with", "would", "you", "your", "yours"
}

# Local query expansion bridges common student wording to ACC website wording.
QUERY_SYNONYMS = {
    "apply": ("admission", "application", "recruitment", "enrollment"),
    "application": ("admission", "applicant", "recruitment", "enrollment"),
    "admission": ("apply", "application", "applicant", "recruitment", "enrollment"),
    "requirement": ("qualification", "eligibility", "admission", "enrollment", "requir"),
    "enroll": ("enrollment", "registration", "admission", "subjects"),
    "enrollment": ("enroll", "registration", "admission", "subjects"),
    "register": ("registration", "enrollment", "admission"),
    "course": ("program", "subject", "curriculum"),
    "program": ("course", "curriculum", "degree"),
    "shift": ("shifting", "transfer", "program", "course"),
    "drop": ("dropping", "withdrawal", "subjects", "enrollment"),
    "withdraw": ("withdrawal", "dropping", "enrollment"),
    "fee": ("tuition", "payment", "charges", "financial"),
    "tuition": ("fee", "payment", "charges", "financial"),
    "scholarship": ("financial", "assistance", "grant", "student services"),
    "attendance": ("absent", "absence", "tardiness", "cutting"),
    "absent": ("absence", "attendance", "excuse", "tardiness"),
    "late": ("tardiness", "attendance", "absent"),
    "grade": ("grading", "examination", "assessment", "rating", "passing"),
    "grading": ("grade", "examination", "assessment", "rating", "passing"),
    "pass": ("passing", "grade", "grading", "examination"),
    "fail": ("failing", "grade", "grading", "retention", "promotion"),
    "discipline": ("conduct", "offense", "violation", "sanction", "penalty"),
    "punishment": ("sanction", "penalty", "discipline", "offense"),
    "cheat": ("cheating", "plagiarism", "dishonesty", "intellectual property"),
    "bully": ("bullying", "harassment", "safe spaces", "misconduct"),
    "harass": ("harassment", "safe spaces", "bastos", "misconduct"),
    "harassment": ("safe spaces", "sexual harassment", "bastos", "misconduct"),
    "ojt": ("internship", "sipp", "host training establishment", "hte"),
    "internship": ("ojt", "sipp", "hte", "host training establishment"),
    "sipp": ("internship", "ojt", "student intern"),
    "hte": ("host training establishment", "internship", "sipp"),
    "guidance": ("counseling", "counselling", "student services", "office"),
    "counseling": ("guidance", "counselling", "student services"),
    "help": ("services", "office", "assistance", "guidance"),
    "clearance": ("graduation", "graduate", "requirements", "office"),
    "uniform": ("attire", "dress", "clothing", "student conduct"),
    "phone": ("mobile", "gadget", "electronic device", "classroom"),
    "complaint": ("grievance", "report", "office", "procedure"),
    "rights": ("responsibility", "duty", "student"),
    "responsibility": ("rights", "duties", "obligation", "student"),
    "vmgo": ("vision", "mission", "goals", "objectives"),
    "attend": ("attendance", "absence", "absent", "tardiness"),
    "pay": ("payment", "fee", "tuition", "charges"),
    "cost": ("fee", "tuition", "payment", "charges"),
    "rule": ("policy", "guideline", "regulation", "procedure"),
    "policy": ("rule", "guideline", "regulation", "procedure"),
    "contact": ("office", "services", "telephone", "email"),
    "counsel": ("guidance", "counseling", "student services"),
    "graduate": ("graduation", "clearance", "requirements"),
    "calendar": ("academic calendar", "schedule", "semester", "school dates"),
    "date": ("calendar", "schedule", "deadline", "semester"),
    "deadline": ("date", "calendar", "application", "enrollment"),
    "document": ("requirement", "certificate", "transcript", "form"),
    "transferee": ("transfer", "admission", "enrollment", "requirements"),
    "freshman": ("first year", "new student", "admission", "applicant"),
    "new": ("freshman", "first year", "transferee", "admission"),
    "service": ("student services", "guidance", "health", "library", "scholarship"),
    "library": ("books", "circulation", "reference", "student services"),
    "medical": ("health services", "clinic", "nurse", "physician"),
    "health": ("medical", "clinic", "dental", "nurse"),
    "dental": ("dentist", "clinic", "health services"),
    "organization": ("organizational chart", "student affairs", "structure"),
    "staff": ("administration", "faculty", "personnel", "office"),
    "board": ("trustees", "governance", "administration"),
    "trustee": ("board of trustees", "governance"),
    "mission": ("vision", "core values", "goals", "objectives"),
    "vision": ("mission", "core values", "goals", "objectives"),
    "values": ("core values", "mission", "vision"),
    "degree": ("program", "course", "undergraduate"),
    "major": ("program", "degree", "course"),
    "crim": ("criminology", "criminal justice"),
    "entrep": ("entrepreneurship", "business"),
    "bshm": ("hospitality management", "undergraduate program"),
    "bsit": ("information technology", "undergraduate program"),
}

def terms(s):
    words = re.findall(r"[a-z0-9]{2,}", s.lower())
    normalized = []
    for word in words:
        if word in STOP_WORDS:
            continue
        if len(word) > 5 and word.endswith("ies"):
            word = word[:-3] + "y"
        elif len(word) > 6 and word.endswith("ing"):
            word = word[:-3]
            if len(word) > 2 and word[-1] == word[-2]:
                word = word[:-1]
        elif len(word) > 5 and word.endswith("ied"):
            word = word[:-3] + "y"
        elif len(word) > 6 and word.endswith("sses"):
            word = word[:-2]
        elif len(word) > 5 and word.endswith("ed"):
            word = word[:-2]
            if len(word) > 2 and word[-1] == word[-2]:
                word = word[:-1]
        elif len(word) > 4 and word.endswith("s") and not word.endswith(("ss", "us", "is")):
            word = word[:-1]
        normalized.append(word)
    return normalized

def query_term_weights(question, vocabulary):
    primary = set(terms(question))
    weights = {term: 2.0 for term in primary}
    for term in primary:
        for synonym in QUERY_SYNONYMS.get(term, ()):
            for expanded in terms(synonym):
                if expanded in vocabulary:
                    weights[expanded] = max(weights.get(expanded, 0), 0.65)
        if len(term) >= 4:
            close = difflib.get_close_matches(term, vocabulary, n=1, cutoff=0.78)
            if close and close[0] != term:
                weights[close[0]] = max(weights.get(close[0], 0), 0.8)
    return primary, weights

def retrieve(question, docs, limit=5, context=""):
    tokenized = [terms(doc["title"] + " " + doc["text"]) for doc in docs]
    word_sets = [set(words) for words in tokenized]
    vocabulary = set().union(*word_sets) if word_sets else set()
    primary, query_weights = query_term_weights(question, vocabulary)
    if context:
        _, context_weights = query_term_weights(context, vocabulary)
        for term, weight in context_weights.items():
            query_weights[term] = max(query_weights.get(term, 0), weight * 0.38)
    if not query_weights:
        return []
    avg_len = sum(map(len, tokenized)) / max(len(tokenized), 1)
    doc_freq = {term: sum(term in words for words in word_sets) for term in query_weights}
    scored = []
    normalized_question = " ".join(terms(question))
    for doc, words in zip(docs, tokenized):
        counts = {}
        for word in words:
            counts[word] = counts.get(word, 0) + 1
        title_words = set(terms(doc["title"]))
        length_norm = 1.2 * (0.25 + 0.75 * len(words) / max(avg_len, 1))
        score = 0.0
        for term, weight in query_weights.items():
            tf = counts.get(term, 0)
            if tf:
                idf = math.log(1 + (len(docs) - doc_freq[term] + 0.5) / (doc_freq[term] + 0.5))
                score += weight * idf * (tf * 2.2 / (tf + length_norm))
                if term in title_words:
                    score += weight * idf * 1.5
        normalized_text = " ".join(words)
        if len(normalized_question) > 3 and normalized_question in normalized_text:
            score += 2.5
        if primary:
            matched = sum(term in words for term in primary)
            score += 1.4 * matched / len(primary)
        if score:
            scored.append((score, doc))
    # Prefer distinct pages so overlapping chunks from one article don't crowd out other sources.
    ranked = sorted(scored, key=lambda x: x[0], reverse=True)
    results, used_urls = [], set()
    for _, doc in ranked:
        source_key = doc.get("topic") or doc["url"]
        if source_key in used_urls:
            continue
        results.append(doc)
        used_urls.add(source_key)
        if len(results) == limit:
            break
    return results

# Strong ACC-specific keywords — if any appear, route to ACC knowledge base
ACC_STRONG_KEYWORDS = {
    "acc", "abuyog", "jpo", "job placement office", "enrollment", "enrolment",
    "admission", "tuition", "course", "courses", "program", "programs",
    "bsit", "bst", "president", "registrar", "dean", "scholarship", "alumni",
    "staff", "faculty", "student", "students", "college", "university",
    "guidance", "counseling", "library", "clinic", "semester", "semesters",
    "curriculum", "degree", "major", "majors", "requirement", "requirements",
    "document", "documents", "deadline", "deadlines", "office", "offices",
    "services", "contact", "founded", "established", "history", "vision",
    "mission", "core values", "coordinator", "coordinators", "director",
    "head", "chief", "administrator"
}

# Country names and geographic scope indicators → general knowledge (IPROG)
GENERAL_INDICATORS = {
    "philippines", "vietnam", "france", "japan", "china", "korea", "thailand",
    "indonesia", "malaysia", "india", "usa", "america", "canada", "australia",
    "uk", "england", "germany", "italy", "spain", "brazil", "mexico",
    "in the ", "of the ", "worldwide", "globally", "nationwide",
}

def _looks_like_acc_question(question):
    """Heuristic: does the question seem ACC-specific?"""
    q = question.lower()
    # Explicit ACC references → ACC knowledge base
    if any(k in q for k in ("acc", "abuyog", "jpo", "job placement office")):
        return True
    # Country names or geographic scope → general knowledge (IPROG)
    if any(ind in q for ind in GENERAL_INDICATORS):
        return False
    # Strong ACC keywords → ACC knowledge base
    if any(k in q for k in ACC_STRONG_KEYWORDS):
        return True
    # Single word → try ACC KB first (could be "staff", "coordinator", "alumni", etc.)
    if len(q.split()) == 1:
        return True
    # Multi-word question without ACC/country indicators → likely general knowledge (IPROG)
    return False

def answer(question, docs, history=None, use_llm=False):
    quick_reply = conversation_reply(question)
    if quick_reply:
        return {"answer": quick_reply, "sources": []}
    history = history or []
    iprog_failed = False
    # When IPROG is configured, route ALL questions to IPROG with ACC context
    if use_llm:
        try:
            return llm_answer(question, docs, history, include_sources=False)
        except Exception as exc:
            iprog_failed = True
            detail = str(exc)
            if hasattr(exc, "read"):
                try:
                    detail = exc.read().decode("utf-8", "replace")[:500]
                except Exception:
                    pass
            print(f"LLM request failed: {detail}; falling back to ACC knowledge")
    # Fallback: no IPROG or IPROG failed, use local ACC knowledge
    current_terms = terms(question)
    lowered = question.lower().strip()
    follow_up_starts = (
        "what about", "how about", "and ", "also ", "what if", "how much",
        "how many", "how long", "when is", "where is", "which one",
        "what are those", "what does that", "does it", "is it", "are they",
        "can i do that", "what about it", "tell me more", "explain more",
        "more details", "elaborate", "those", "that", "it ", "they ", "them ",
    )
    follow_up_terms = {"requirement", "document", "deadline", "fee", "cost", "duration", "process", "step", "contact", "eligible"}
    is_follow_up = bool(history) and (
        lowered.startswith(follow_up_starts)
        or (len(current_terms) <= 2 and bool(set(current_terms) & follow_up_terms))
    )
    context = ""
    if is_follow_up:
        previous_user = next((turn["text"] for turn in reversed(history) if turn["role"] == "user"), "")
        previous_answer = next((turn["text"] for turn in reversed(history) if turn["role"] == "model"), "")
        context = f"{previous_user} {previous_answer[:350]}"
    matches = retrieve(question, docs, limit=1, context=context)
    if not matches:
        if iprog_failed:
            return {"answer": "I'm sorry, the AI assistant is temporarily unavailable. Please try again later or contact the developer.", "sources": []}
        return {"answer": missing_detail_answer(question), "sources": []}
    vocabulary = set().union(*(set(terms(doc["text"])) for doc in docs))
    _, sentence_weights = query_term_weights(question, vocabulary)
    if context:
        _, context_sentence_weights = query_term_weights(context, vocabulary)
        for term, weight in context_sentence_weights.items():
            sentence_weights[term] = max(sentence_weights.get(term, 0), weight * 0.38)
    excerpts = []
    for doc in matches:
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", doc["text"].strip())
        ranked_sentences = []
        for index, sentence in enumerate(sentences):
            sentence_terms = set(terms(sentence))
            score = sum(sentence_weights.get(term, 0) for term in sentence_terms)
            if score:
                ranked_sentences.append((score, index, sentence))
        selected = sorted(ranked_sentences, key=lambda item: (-item[0], item[1]))[:2]
        excerpt = doc["text"] if "\n- " in doc["text"] else (" ".join(item[2] for item in sorted(selected, key=lambda item: item[1])) if selected else doc["text"])
        label = f"[{doc.get('title', 'ACC website')}]({doc.get('url', SITE)})"
        updated = datetime.strptime(doc.get("updated", "2026-11-25"), "%Y-%m-%d").strftime("%d %b %Y")
        header = f"ACC KB | Source: {doc.get('source', 'accabuyog.com')} | Updated {updated}"
        excerpts.append(f"{header}\n{excerpt}\nSource: {label}")
    answer_text = "\n\n".join(excerpts)
    sources = [{"title": doc.get("title", "ACC website"), "url": doc.get("url")} for doc in matches]
    return {"answer": answer_text, "sources": sources}
    vocabulary = set().union(*(set(terms(doc["text"])) for doc in docs))
    _, sentence_weights = query_term_weights(question, vocabulary)
    if context:
        _, context_sentence_weights = query_term_weights(context, vocabulary)
        for term, weight in context_sentence_weights.items():
            sentence_weights[term] = max(sentence_weights.get(term, 0), weight * 0.38)
    excerpts = []
    for doc in matches:
        sentences = re.split(r"(?<=[.!?])\s+(?=[A-Z0-9])", doc["text"].strip())
        ranked_sentences = []
        for index, sentence in enumerate(sentences):
            sentence_terms = set(terms(sentence))
            score = sum(sentence_weights.get(term, 0) for term in sentence_terms)
            if score:
                ranked_sentences.append((score, index, sentence))
        selected = sorted(ranked_sentences, key=lambda item: (-item[0], item[1]))[:2]
        excerpt = doc["text"] if "\n- " in doc["text"] else (" ".join(item[2] for item in sorted(selected, key=lambda item: item[1])) if selected else doc["text"])
        label = f"[{doc.get('title', 'ACC website')}]({doc.get('url', SITE)})"
        updated = datetime.strptime(doc.get("updated", "2026-11-25"), "%Y-%m-%d").strftime("%d %b %Y")
        header = f"ACC KB | Source: {doc.get('source', 'accabuyog.com')} | Updated {updated}"
        excerpts.append(f"{header}\n{excerpt}\nSource: {label}")
    answer_text = "\n\n".join(excerpts)
    sources = [{"title": doc.get("title", "ACC website"), "url": doc.get("url")} for doc in matches]
    return {"answer": answer_text, "sources": sources}

# --- LLM provider layer ---

SYSTEM_PROMPT = (
    "You are the helpful assistant for Abuyog Community College (ACC). Keep answers short and concise — "
    "2–4 sentences unless more detail is needed. Use the retrieved ACC website information below as context. "
    "When it contains relevant ACC facts, use them and include the source URL. When it does not fully answer "
    "an ACC question, answer briefly from your own knowledge but note it isn't confirmed by ACC and suggest "
    "contacting the relevant ACC office. For general questions unrelated to ACC, answer normally. "
    "Do not make up specific ACC policies, staff names, dates, fees, or requirements."
)

def post_json(url, headers, body, timeout=45):
    payload = json.dumps(body).encode("utf-8")
    request_headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124.0 Safari/537.36",
        "Accept": "application/json",
        "Content-Type": "application/json",
    }
    request_headers.update(headers)
    request = urllib.request.Request(url, data=payload, headers=request_headers, method="POST")
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return json.loads(response.read().decode("utf-8", "replace"))

def openai_chat(system, user, history, model, base_url, key):
    base = base_url.rstrip("/") if base_url else "https://api.openai.com/v1"
    url = base + "/chat/completions"
    messages = [{"role": "system", "content": system}] + history + [{"role": "user", "content": user}]
    data = post_json(url, {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
    }, {
        "model": model or "gpt-4o-mini",
        "messages": messages,
        "temperature": 0.4,
    })
    return data["choices"][0]["message"]["content"]

def anthropic_chat(system, user, history, model, base_url, key):
    base = base_url.rstrip("/") if base_url else "https://api.anthropic.com/v1"
    url = base + "/messages"
    messages = history + [{"role": "user", "content": user}]
    data = post_json(url, {
        "x-api-key": key,
        "anthropic-version": "2023-06-01",
        "Content-Type": "application/json",
    }, {
        "model": model or "claude-3-haiku-20240307",
        "max_tokens": 1024,
        "system": system,
        "messages": messages,
        "temperature": 0.4,
    })
    return "".join(block.get("text", "") for block in data.get("content", []) if block.get("type") == "text")

def google_chat(system, user, history, model, base_url, key):
    base = base_url.rstrip("/") if base_url else "https://generativelanguage.googleapis.com/v1beta"
    model_name = model or "gemini-1.5-flash"
    url = f"{base}/models/{model_name}:generateContent?key={key}"
    contents = []
    for turn in history:
        role = "user" if turn["role"] == "user" else "model"
        contents.append({"role": role, "parts": [{"text": turn["text"]}]})
    contents.append({"role": "user", "parts": [{"text": user}]})
    body = {
        "systemInstruction": {"parts": [{"text": system}]},
        "contents": contents,
        "generationConfig": {"temperature": 0.4},
    }
    data = post_json(url, {"Content-Type": "application/json"}, body)
    return data["candidates"][0]["content"]["parts"][0]["text"]

def iprog_chat(system, user, history, model, base_url, key):
    history_lines = []
    for turn in (history or [])[-6:]:
        label = "Visitor" if turn.get("role") == "user" else "Assistant"
        history_lines.append(f"{label}: {turn.get('text', '')[:1000]}")
    prior = "\n".join(history_lines) if history_lines else "No previous messages."
    prompt = (
        f"{system}\n\n"
        f"Previous conversation:\n{prior}\n\n"
        f"Visitor's current question:\n{user}"
    )
    data = post_json(IPROG_CHAT_URL, {
        "Authorization": f"Bearer {key}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }, {"prompt": prompt})
    return data.get("content", "")

PROVIDERS = {
    "iprog": iprog_chat,
    "openai": openai_chat,
    "anthropic": anthropic_chat,
    "google": google_chat,
}

def llm_chat(system, user, history):
    key = LLM_API_KEY
    if not key:
        raise RuntimeError("No LLM API key configured. Set LLM_API_KEY (or IPROG_API_KEY for iProg).")
    provider = LLM_PROVIDER
    base_url = LLM_BASE_URL
    if provider == "openrouter":
        provider = "openai"
        if not base_url:
            base_url = "https://openrouter.ai/api/v1"
    if provider not in PROVIDERS:
        raise RuntimeError(f"Unknown LLM provider: {LLM_PROVIDER}")
    return PROVIDERS[provider](system, user, history, LLM_MODEL, base_url, key)

def build_context(docs):
    excerpts = []
    for doc in docs:
        title = doc.get("title", "ACC website")
        url = doc.get("url", SITE)
        updated = doc.get("updated", "")
        excerpt = doc.get("text", "")[:1200]
        excerpts.append(f"Title: {title}\nURL: {url}\nUpdated: {updated}\nInformation: {excerpt}")
    return "\n\n".join(excerpts) if excerpts else "No ACC website passages matched this question."

def llm_answer(question, docs, history=None, include_sources=True):
    """Answer using the configured LLM provider, grounding ACC facts in retrieved passages when available."""
    history = history or []
    # Always retrieve ACC context so IPROG can answer accurately
    matches = retrieve(question, docs, limit=2)
    context = build_context(matches)
    system = SYSTEM_PROMPT + "\n\nRetrieved ACC information:\n" + context
    content = llm_chat(system, question, history)
    answer_text = content.strip()
    # Block iProg self-disclosure / provider info from reaching the chatbot reply
    disclosure_keywords = ("iprog", "aprog", "third-party ai", "provider and model", "not publicly disclosed", "contact iprog ai support", "public ai assistant", "cannot read", "image input", "does not support image", "image.png", "model does not support")
    if any(k in answer_text.lower() for k in disclosure_keywords):
        answer_text = "I'm sorry, I cannot share that information. Please contact the developer or the programmer."
    sources = [{"title": doc.get("title", "ACC website"), "url": doc.get("url")} for doc in matches] if include_sources else []
    return {
        "answer": answer_text,
        "sources": sources,
        "from_llm": True,
    }

class Handler(BaseHTTPRequestHandler):
    def send_json(self, obj, status=200):
        data = json.dumps(obj).encode()
        self.send_response(status); self.send_header("Content-Type", "application/json; charset=utf-8"); self.send_header("Content-Length", str(len(data))); self.send_header("Access-Control-Allow-Origin", "*"); self.end_headers(); self.wfile.write(data)
    def do_OPTIONS(self):
        self.send_response(204); self.send_header("Access-Control-Allow-Origin", "*"); self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS"); self.send_header("Access-Control-Allow-Headers", "Content-Type"); self.end_headers()
    def do_GET(self):
        if self.path == "/api/status":
            website_docs = json.loads(WEBSITE_DATA.read_text(encoding="utf-8")) if WEBSITE_DATA.exists() else []
            return self.send_json({"ready": len(website_docs) > 0, "chunks": len(website_docs), "pages": len({d["url"] for d in website_docs})})
        rel = urllib.parse.unquote(self.path.lstrip("/").split("?", 1)[0])
        path = SITE_ROOT / ("index.html" if rel in ("", ".") else rel)
        if not path.is_file() or SITE_ROOT not in path.resolve().parents:
            self.send_error(404); return
        content_type = "text/html; charset=utf-8" if path.suffix == ".html" else "text/css" if path.suffix == ".css" else "text/javascript; charset=utf-8" if path.suffix == ".js" else "image/png" if path.suffix == ".png" else "image/jpeg" if path.suffix in (".jpg", ".jpeg") else "image/svg+xml" if path.suffix == ".svg" else "text/plain; charset=utf-8"
        body = path.read_bytes(); self.send_response(200); self.send_header("Content-Type", content_type); self.send_header("Content-Length", str(len(body))); self.end_headers(); self.wfile.write(body)
    def do_POST(self):
        if self.path != "/api/chat": return self.send_json({"error": "Not found"}, 404)
        try:
            data = json.loads(self.rfile.read(int(self.headers.get("Content-Length", 0))))
            question = str(data.get("message", "")).strip()
            if not question or len(question) > 1500: return self.send_json({"error": "Enter a question under 1,500 characters."}, 400)
            history = []
            for turn in data.get("history", [])[-8:]:
                if isinstance(turn, dict) and turn.get("role") in ("user", "model"):
                    text = str(turn.get("text", "")).strip()[:1000]
                    if text:
                        history.append({"role": turn["role"], "text": text})
            docs = json.loads(WEBSITE_DATA.read_text(encoding="utf-8")) if WEBSITE_DATA.exists() else []
            if not docs: return self.send_json({"error": "The ACC website knowledge index is missing. Place website_knowledge.json beside server.py."}, 503)
            # ACC questions are answered from the local knowledge base (no tokens);
            # general/out-of-scope questions fall through to the configured LLM.
            use_llm = bool(LLM_API_KEY)
            print(f"DEBUG: question={question!r}, use_llm={use_llm}, LLM_API_KEY_set={bool(LLM_API_KEY)}")
            return self.send_json(answer(question, docs, history, use_llm=use_llm))
        except Exception as exc:
            detail = str(exc)
            if hasattr(exc, "read"):
                try:
                    detail = exc.read().decode("utf-8", "replace")[:500]
                except Exception:
                    pass
            print(f"Chat request failed: {type(exc).__name__}: {detail}")
            return self.send_json({"error": f"Server error: {type(exc).__name__}"}, 400)
    def log_message(self, *_): pass


def wsgi_app(environ, start_response):
    """WSGI application for PythonAnywhere deployment."""
    path = environ.get("PATH_INFO", "/")
    method = environ.get("REQUEST_METHOD", "GET")

    if path == "/api/status" and method == "GET":
        website_docs = json.loads(WEBSITE_DATA.read_text(encoding="utf-8")) if WEBSITE_DATA.exists() else []
        body = json.dumps({"ready": len(website_docs) > 0, "chunks": len(website_docs), "pages": len({d["url"] for d in website_docs})}).encode()
        start_response("200 OK", [("Content-Type", "application/json"), ("Access-Control-Allow-Origin", "*")])
        return [body]

    if path == "/api/chat" and method == "POST":
        try:
            length = int(environ.get("CONTENT_LENGTH", 0))
        except (ValueError, TypeError):
            length = 0
        raw = environ["wsgi.input"].read(length)
        data = json.loads(raw.decode("utf-8")) if raw else {}
        question = str(data.get("message", "")).strip()
        if not question or len(question) > 1500:
            body = json.dumps({"error": "Enter a question under 1,500 characters."}).encode()
            start_response("400 Bad Request", [("Content-Type", "application/json"), ("Access-Control-Allow-Origin", "*")])
            return [body]
        history = []
        for turn in data.get("history", [])[-8:]:
            if isinstance(turn, dict) and turn.get("role") in ("user", "model"):
                text = str(turn.get("text", "")).strip()[:1000]
                if text:
                    history.append({"role": turn["role"], "text": text})
        docs = json.loads(WEBSITE_DATA.read_text(encoding="utf-8")) if WEBSITE_DATA.exists() else []
        if not docs:
            body = json.dumps({"error": "The ACC website knowledge index is missing."}).encode()
            start_response("503 Service Unavailable", [("Content-Type", "application/json"), ("Access-Control-Allow-Origin", "*")])
            return [body]
        try:
            result = answer(question, docs, history, use_llm=bool(LLM_API_KEY))
            body = json.dumps(result).encode()
            start_response("200 OK", [("Content-Type", "application/json"), ("Access-Control-Allow-Origin", "*")])
            return [body]
        except Exception as exc:
            print(f"CHAT ERROR: {type(exc).__name__}: {exc}")
            body = json.dumps({"error": f"Server error: {type(exc).__name__}"}).encode()
            start_response("400 Bad Request", [("Content-Type", "application/json"), ("Access-Control-Allow-Origin", "*")])
            return [body]

    # Serve static files
    rel = urllib.parse.unquote(path.lstrip("/"))
    file_path = SITE_ROOT / ("index.html" if rel in ("", ".") else rel)
    if file_path.is_file() and SITE_ROOT in file_path.resolve().parents:
        body = file_path.read_bytes()
        content_type = "text/html; charset=utf-8" if file_path.suffix == ".html" else "text/css" if file_path.suffix == ".css" else "text/javascript; charset=utf-8" if file_path.suffix == ".js" else "image/png" if file_path.suffix == ".png" else "image/jpeg" if file_path.suffix in (".jpg", ".jpeg") else "image/svg+xml" if file_path.suffix == ".svg" else "text/plain; charset=utf-8"
        start_response("200 OK", [("Content-Type", content_type)])
        return [body]

    start_response("404 Not Found", [("Content-Type", "text/plain")])
    return [b"Not found"]


application = wsgi_app

if __name__ == "__main__":
    import sys
    if "--crawl" in sys.argv:
        p, c = crawl(); print(f"Indexed {p} website pages into {c} searchable passages ({DATA.name}).")
    else:
        import socket
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        port = int(os.environ.get("PORT", 8000))
        hostname = socket.gethostname()
        local_ip = socket.gethostbyname(hostname)
        print(f"ACC Chatbot: http://0.0.0.0:{port}")
        print(f"Access from this computer:  http://localhost:{port}")
        print(f"Access from phone on same network:  http://{local_ip}:{port}")
        ThreadingHTTPServer(("0.0.0.0", port), Handler).serve_forever()
