"""Prototype de relecture : aucune fiche publique sans validation explicite."""
import csv
from contextlib import contextmanager
import re
import uuid
import hmac
import io
import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Literal

import httpx
from dotenv import load_dotenv
from fastapi import Depends, FastAPI, Header, HTTPException, Request
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict, HttpUrl

from app.nombres import numbers
from pypdf import PdfReader

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / '.env')
FIELDS = ('resultat', 'chiffres', 'limites', 'recommandations')
CHECK_VERSION = 2

def open_prototype():
    # Fermé par défaut : seule la valeur explicite « true » ouvre l'atelier.
    return os.getenv('OPEN_PROTOTYPE', 'false').strip().lower() == 'true'

def now():
    return datetime.now(timezone.utc).isoformat()

def check(source, content):
    expected = {n for p in source['passages'] for n in numbers(p['text'])}
    by_field = {field: numbers(text) for field, text in content.items()}
    actual = {n for found in by_field.values() for n in found}
    # Champs où chaque nombre du corpus a un sens, déclarés dans les faits structurés.
    places = {}
    for fact in source.get('facts', []):
        if 'valeur' in fact and 'champs' in fact:
            places.setdefault(str(fact['valeur']), set()).update(fact['champs'])
    moved = [{'nombre': n, 'champ': field, 'attendus': sorted(places[n])}
             for field, found in by_field.items() for n in found
             if n in places and field not in places[n]]
    return {'version': CHECK_VERSION, 'manquants': sorted(expected - actual), 'nouveaux': sorted(actual - expected),
            'deplaces': moved,
            'avertissement': 'Ce contrôle ne vérifie ni le sens, ni les acteurs, ni la causalité. Une relecture reste obligatoire.'}

def has_anomaly(checks):
    return any(checks[k] for k in ('manquants', 'nouveaux', 'deplaces'))

class Content(BaseModel):
    model_config = ConfigDict(extra='forbid')
    resultat: str = Field(min_length=10, max_length=5000)
    chiffres: str = Field(min_length=5, max_length=5000)
    limites: str = Field(min_length=5, max_length=5000)
    recommandations: str = Field(min_length=5, max_length=5000)

def sentences(text):
    return re.split(r"(?<=[.!?])\s+", text.strip()) if text.strip() else []


CHECKLIST = ("nombres", "pourcentages", "realisation", "causalite", "sources", "acteurs", "reserves", "recommandations")


class Deposit(BaseModel):
    upload_id: str
    pages: list[int] = Field(min_length=1, max_length=12)
    title: str = Field(min_length=5, max_length=300)
    organisation: str = Field(min_length=2, max_length=200)
    report_date: str = Field(pattern=r'^\d{4}(?:-\d{2}-\d{2})?$')
    reference: str = Field(min_length=2, max_length=300)
    project: str = Field(min_length=2, max_length=200)
    locality: str = Field(min_length=2, max_length=200)
    sector: str = Field(min_length=2, max_length=200)
    period: str = Field(min_length=4, max_length=200)
    url: HttpUrl
    public_document: bool


class Generated(BaseModel):
    content: Content
    citations: dict[str, list[list[str]]]


class Edit(BaseModel):
    content: Content
    correction: str = Field(min_length=5, max_length=3000)
    citations: dict[str, list[list[str]]] | None = None

class Review(BaseModel):
    pseudonyme: str = Field(min_length=2, max_length=60, pattern=r'^[\w -]+$')
    chiffres: int = Field(ge=0, le=2)
    constats: int = Field(ge=0, le=2)
    recommandations: int = Field(ge=0, le=2)
    erreurs_graves: list[Literal['chiffre modifié', 'constat inversé', 'recommandation inventée', 'autre erreur grave']] = []
    justification_nombres: str = Field(default='', max_length=3000)
    confirmation_sources: bool
    checklist: dict[str, Literal["verifie", "sans_objet"]] = Field(default_factory=dict)
    decision: Literal['publier', 'refuser']


def create_app(db_path=None):
    app = FastAPI(title='Clair_Eval', docs_url=None, redoc_url=None, openapi_url=None)
    path = Path(db_path or os.getenv('DATABASE_PATH', ROOT / 'data/clair_eval.sqlite'))
    path.parent.mkdir(parents=True, exist_ok=True)
    source = json.loads((ROOT / 'corpus/pam-2025.json').read_text(encoding='utf-8'))
    prompt = (ROOT / 'prompts/simplification_v2.txt').read_text(encoding='utf-8')

    @contextmanager
    def connection():
        con = sqlite3.connect(path)
        con.row_factory = sqlite3.Row
        try:
            with con:
                yield con
        finally:
            con.close()

    with connection() as con:
        con.executescript('''CREATE TABLE IF NOT EXISTS versions (
        id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, model TEXT NOT NULL,
        prompt TEXT NOT NULL, raw TEXT NOT NULL, content TEXT NOT NULL,
        correction TEXT NOT NULL, source TEXT NOT NULL, checks TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY, version_id INTEGER NOT NULL,
        created_at TEXT NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS publication (id INTEGER PRIMARY KEY CHECK(id=1), version_id INTEGER NOT NULL);''')
        if not con.execute('SELECT id FROM versions LIMIT 1').fetchone():
            content = source['brouillon']
            con.execute('INSERT INTO versions VALUES(NULL,?,?,?,?,?,?,?,?)',
                (now(), 'brouillon préparé avec Codex — sans appel API', prompt, json.dumps(content, ensure_ascii=False),
                 json.dumps(content, ensure_ascii=False), 'Proposition initiale, non relue.', json.dumps(source, ensure_ascii=False), json.dumps(check(source, content))))

    with connection() as con:
        con.executescript('''CREATE TABLE IF NOT EXISTS report_publications (report_id TEXT PRIMARY KEY, version_id INTEGER NOT NULL);
        CREATE TABLE IF NOT EXISTS uploads (id TEXT PRIMARY KEY, created_at TEXT NOT NULL, pages TEXT NOT NULL);''')

    def auth(authorization: str = Header(default='')):
        if open_prototype():
            return
        token = os.getenv('REVIEW_TOKEN', '')
        if not token:
            raise HTTPException(503, 'Configurer REVIEW_TOKEN pour activer la relecture.')
        if not hmac.compare_digest(authorization, 'Bearer ' + token):
            raise HTTPException(401, 'Clé de relecture incorrecte.')

    def control_source(saved):
        # Mêmes passages : utiliser les emplacements attendus du corpus actuel.
        return source | {k: saved[k] for k in ('citations',) if k in saved} if saved['passages'] == source['passages'] else saved

    def get_version(con, vid):
        row = con.execute('SELECT * FROM versions WHERE id=?', (vid,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Version introuvable.')
        d = dict(row)
        for k in ('content', 'source', 'checks'):
            d[k] = json.loads(d[k])
        if d['checks'].get('version') != CHECK_VERSION:
            # Ancien contrôle : recalculer sans modifier la ligne enregistrée.
            d['checks'] = check(control_source(d['source']), d['content']) | {'controle_initial': d['checks']}
        return d

    @app.middleware('http')
    async def headers(request, call_next):
        response = await call_next(request)
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['Referrer-Policy'] = 'no-referrer'
        response.headers['Content-Security-Policy'] = "default-src 'self'; style-src 'self'; script-src 'self'; img-src 'self' data:; frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
        response.headers['Cache-Control'] = 'no-store'
        return response

    @app.get('/api/config')
    def config():
        return {'open_prototype': open_prototype()}

    @app.get('/health')
    def health():
        return {'status': 'ok'}

    @app.get('/')
    def home():
        return FileResponse(ROOT / 'app/static/catalogue.html')

    @app.get('/f/{report_id}')
    def fiche(report_id: str):
        return FileResponse(ROOT / 'app/static/index.html')

    def pubrow(con, report_id):
        if report_id == 'cantines':
            return con.execute('SELECT version_id FROM publication WHERE id=1').fetchone()
        return con.execute('SELECT version_id FROM report_publications WHERE report_id=?', (report_id,)).fetchone()

    def report_of(v):
        return v['source'].get('report_id', 'cantines')

    def latest_id(con, report_id):
        return con.execute("SELECT MAX(id) FROM versions WHERE COALESCE(json_extract(source, '$.report_id'), 'cantines')=?", (report_id,)).fetchone()[0]

    def citations_for(v):
        return v['source'].get('citations') or {field: [v['source'].get('passages_par_champ', {}).get(field, []) for _ in sentences(text)] for field, text in v['content'].items()}

    def valid_citations(content, citations, reference):
        ids = {p['id'] for p in reference['passages']}
        return set(citations) == set(FIELDS) and all(
            len(citations[field]) == len(sentences(content[field])) and all(
                refs and set(refs) <= ids for refs in citations[field]) for field in FIELDS)

    def catalogue_data():
        reports = json.loads((ROOT / 'corpus/catalogue.json').read_text())
        with connection() as con:
            pub = con.execute('SELECT version_id FROM publication WHERE id=1').fetchone()
        for report in reports:
            report['summary_status'] = ('available' if pub else 'pending') if report['summary_key'] else 'unavailable'
        with connection() as con:
            for row in con.execute('SELECT version_id FROM report_publications'):
                v = get_version(con, row[0]); src = v['source']
                reports.append({'id': src['report_id'], 'title': src['title'], 'description': v['content']['resultat'],
                    'organisation': src['organisation'], 'year': src['report_date'][:4], 'year_note': 'Date déclarée dans le rapport',
                    'type': 'Rapport d’évaluation', 'period': src['period'], 'categories': [src['sector']],
                    'zones': [src['locality']], 'project': src['project'], 'language': 'Français',
                    'source_url': src['url'], 'pdf_url': src['url'], 'summary_key': src['report_id'],
                    'summary_status': 'available', 'verified_at': None})
        return reports

    @app.get('/api/catalogue')
    def catalogue():
        return {'reports': catalogue_data(), 'scope': 'Sélection de rapports publics concernant la Côte d’Ivoire. Catalogue non exhaustif.'}

    @app.get('/api/rapports/{report_id}')
    def report_detail(report_id: str):
        report = next((r for r in catalogue_data() if r['id'] == report_id), None)
        if report is None:
            raise HTTPException(404, 'Rapport introuvable.')
        return report

    @app.get('/rapports/{report_id}')
    def report_page(report_id: str):
        report_detail(report_id)
        return FileResponse(ROOT / 'app/static/rapport.html')

    @app.get('/relecture')
    def review_page():
        return FileResponse(ROOT / 'app/static/relecture.html')

    @app.get('/api/publication')
    def published(report_id: str = 'cantines'):
        with connection() as con:
            row = pubrow(con, report_id)
            if not row:
                return {'published': False}
            v = get_version(con, row[0])
            reference = control_source(v['source'])
            review_row = con.execute("SELECT created_at FROM reviews WHERE version_id=? AND json_extract(payload, '$.decision')='publier' ORDER BY id DESC LIMIT 1", (v['id'],)).fetchone()
            return {'published': True, 'version': v['id'], 'content': v['content'],
                    'reviewed_at': review_row[0] if review_row else None, 'citations': citations_for(v),
                    'source': {k: reference.get(k, '') for k in ('title', 'url', 'period', 'references', 'organisation', 'report_date', 'project', 'locality')} | {
                        'passages': [{k: p[k] for k in ('id', 'page_pdf', 'section', 'text')} for p in reference['passages']],
                        'passages_par_champ': reference.get('passages_par_champ')},
                    'mention': 'relue par une personne'}

    @app.get('/api/atelier', dependencies=[Depends(auth)])
    def atelier(report_id: str = 'cantines'):
        with connection() as con:
            ids = [r[0] for r in con.execute("SELECT id FROM versions WHERE COALESCE(json_extract(source, '$.report_id'), 'cantines')=? ORDER BY id DESC", (report_id,))]
            pub = pubrow(con, report_id)
            if not ids:
                raise HTTPException(404, 'Rapport introuvable.')
            return {'versions': [get_version(con, i) for i in ids],
                    'reviews': [dict(r) | {'payload': json.loads(r['payload'])} for r in con.execute("SELECT reviews.* FROM reviews JOIN versions ON versions.id=reviews.version_id WHERE COALESCE(json_extract(versions.source, '$.report_id'), 'cantines')=? ORDER BY reviews.id DESC", (report_id,))],
                    'published_version': pub[0] if pub else None,
                    'passages_par_champ': source.get('passages_par_champ')}

    @app.post('/api/versions/{vid}/corriger', dependencies=[Depends(auth)])
    def edit(vid: int, body: Edit):
        with connection() as con:
            con.execute('BEGIN IMMEDIATE')
            old = get_version(con, vid)
            latest = latest_id(con, report_of(old))
            if vid != latest:
                raise HTTPException(409, 'Une version plus récente existe. Rechargez l’atelier.')
            content = body.content.model_dump()
            reference = dict(control_source(old['source']))
            citations = body.citations if body.citations is not None else {f: citations_for(old)[f] if content[f] == old['content'][f] else [[] for _ in sentences(content[f])] for f in FIELDS}
            if set(citations) != set(FIELDS) or any(len(citations[f]) != len(sentences(content[f])) for f in FIELDS):
                raise HTTPException(422, 'Associez les sources à chaque phrase du texte actuel.')
            ids = {p['id'] for p in reference['passages']}
            if any(not set(refs) <= ids for rows in citations.values() for refs in rows):
                raise HTTPException(422, 'Passage source inconnu.')
            reference['citations'] = citations
            cur = con.execute('INSERT INTO versions VALUES(NULL,?,?,?,?,?,?,?,?)',
                (now(), old['model'], old['prompt'], old['raw'], json.dumps(content, ensure_ascii=False), body.correction,
                 json.dumps(reference, ensure_ascii=False), json.dumps(check(reference, content))))
            return {'version': cur.lastrowid}

    @app.post('/api/versions/{vid}/relire', dependencies=[Depends(auth)])
    def review(vid: int, body: Review):
        with connection() as con:
            con.execute('BEGIN IMMEDIATE')
            v = get_version(con, vid)
            if vid != latest_id(con, report_of(v)):
                raise HTTPException(409, 'Relisez la dernière version.')
            if body.decision == 'publier':
                if any(t.strip() == 'À rédiger.' for t in v['content'].values()):
                    raise HTTPException(422, 'Rédigez toutes les rubriques avant publication.')
                if set(body.checklist) != set(CHECKLIST) or any(body.checklist[k] != 'verifie' for k in CHECKLIST if k != 'pourcentages'):
                    raise HTTPException(422, 'Complétez toute la liste de contrôle de fidélité.')
                if not valid_citations(v['content'], citations_for(v), v['source']):
                    raise HTTPException(422, 'Chaque phrase doit renvoyer à au moins un passage source.')
                if body.erreurs_graves or min(body.chiffres, body.constats, body.recommandations) < 2 or not body.confirmation_sources:
                    raise HTTPException(422, 'Publication bloquée : sources confirmées, trois notes de 2 et aucune erreur grave requises.')
                if has_anomaly(v['checks']) and len(body.justification_nombres.strip()) < 20:
                    raise HTTPException(422, 'Justifiez précisément chaque anomalie numérique (20 caractères minimum).')
                if report_of(v) == 'cantines':
                    con.execute('INSERT INTO publication VALUES(1,?) ON CONFLICT(id) DO UPDATE SET version_id=excluded.version_id', (vid,))
                else:
                    con.execute('INSERT INTO report_publications VALUES(?,?) ON CONFLICT(report_id) DO UPDATE SET version_id=excluded.version_id', (report_of(v), vid))
            con.execute('INSERT INTO reviews VALUES(NULL,?,?,?)', (vid, now(), body.model_dump_json()))
            return {'decision': body.decision, 'version': vid}

    @app.post('/api/generer', dependencies=[Depends(auth)])
    async def generate(report_id: str = 'cantines'):
        with connection() as con:
            previous_id = latest_id(con, report_id)
            if previous_id is None:
                raise HTTPException(404, 'Rapport introuvable.')
            source = dict(get_version(con, previous_id)['source'])
        key, model = os.getenv('LLM_API_KEY'), os.getenv('LLM_MODEL')
        if not key or not model:
            raise HTTPException(503, 'Aucun fournisseur configuré. Le brouillon existant reste utilisable.')
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(os.getenv('LLM_BASE_URL', 'https://api.openai.com/v1').rstrip('/') + '/chat/completions',
                    headers={'Authorization': 'Bearer ' + key}, json={'model': model, 'store': False,
                    'messages': [{'role': 'system', 'content': prompt}, {'role': 'user', 'content': json.dumps(source['passages'], ensure_ascii=False)}],
                    'response_format': {'type': 'json_object'}})
                response.raise_for_status()
                raw = response.json()['choices'][0]['message']['content']
                result = Generated.model_validate_json(raw)
                content = result.content.model_dump()
                citations = result.citations
                if not valid_citations(content, citations, source):
                    raise ValueError('Sources invalides')
                source['citations'] = citations
        except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError):
            raise HTTPException(502, 'La génération a échoué ou son format est invalide. Aucun brouillon ajouté.')
        with connection() as con:
            con.execute('BEGIN IMMEDIATE')
            if latest_id(con, report_id) != previous_id:
                raise HTTPException(409, 'Une nouvelle version existe. Relancez la génération.')
            cur = con.execute('INSERT INTO versions VALUES(NULL,?,?,?,?,?,?,?,?)', (now(), model, prompt, raw,
                json.dumps(content, ensure_ascii=False), 'Nouvelle proposition API, à relire.', json.dumps(source, ensure_ascii=False), json.dumps(check(source, content))))
            return {'version': cur.lastrowid}

    @app.get('/api/export', dependencies=[Depends(auth)])
    def export(format: Literal['json', 'csv'] = 'json', report_id: str = 'cantines'):
        data = atelier(report_id)
        if format == 'json':
            return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type='application/json', headers={'Content-Disposition': 'attachment; filename="journal.json"'})
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(['version', 'date', 'modele', 'prompt', 'brut', 'corrections', 'final', 'source', 'controles', 'relectures'])
        for v in data['versions']:
            vals = [v['id'], v['created_at'], v['model'], v['prompt'], v['raw'], v['correction'], v['content'], v['source'], v['checks'], [r for r in data['reviews'] if r['version_id'] == v['id']]]
            # Neutraliser les formules de tableur dans les exports CSV.
            texts = [json.dumps(x, ensure_ascii=False) if isinstance(x, (dict,list)) else str(x) for x in vals]
            writer.writerow(["'" + x if x.lstrip().startswith(('=', '+', '-', '@')) else x for x in texts])
        return Response('\ufeff' + out.getvalue(), media_type='text/csv', headers={'Content-Disposition': 'attachment; filename="journal.csv"'})

    @app.get('/depot')
    def deposit_page():
        return FileResponse(ROOT / 'app/static/depot.html')

    @app.get('/api/dossiers', dependencies=[Depends(auth)])
    def dossiers():
        with connection() as con:
            rows = con.execute("SELECT MAX(id) AS id FROM versions GROUP BY COALESCE(json_extract(source, '$.report_id'), 'cantines')").fetchall()
            return [{'id': report_of(v), 'title': v['source']['title'], 'published': bool(pubrow(con, report_of(v)))}
                    for row in rows for v in [get_version(con, row['id'])]]

    @app.post('/api/importer', dependencies=[Depends(auth)])
    async def import_pdf(request: Request):
        # Le fichier ne quitte pas ce serveur ; aucun PDF n'est servi publiquement.
        raw = bytearray()
        async for chunk in request.stream():
            raw.extend(chunk)
            if len(raw) > 8 * 1024 * 1024:
                raise HTTPException(413, 'Le PDF doit faire moins de 8 Mo.')
        if not raw.startswith(b'%PDF-'):
            raise HTTPException(422, 'Choisissez un fichier PDF contenant du texte.')
        def extract():
            try:
                reader = PdfReader(io.BytesIO(raw))
                if reader.is_encrypted or len(reader.pages) > 100:
                    raise ValueError()
                pages = []
                total = 0
                for n, page in enumerate(reader.pages, 1):
                    stream = page.get_contents()
                    if stream is not None and len(stream.get_data()) > 2_000_000:
                        raise ValueError()
                    text = page.extract_text() or ''
                    total += len(text)
                    if total > 400_000:
                        raise ValueError()
                    pages.append({'id': f'page-{n}', 'page_pdf': n, 'section': f'Page PDF {n}', 'text': text.strip()})
                return pages
            except Exception:
                raise HTTPException(422, 'PDF illisible, protégé ou trop complexe. Utilisez un PDF texte de 100 pages maximum.')
        from starlette.concurrency import run_in_threadpool
        pages = await run_in_threadpool(extract)
        if not any(len(p['text']) >= 30 for p in pages):
            raise HTTPException(422, 'Aucun texte exploitable : lecture à vérifier. Les PDF scannés nécessitent une transcription vérifiée ; aucun chiffre ne sera deviné.')
        upload_id = uuid.uuid4().hex
        with connection() as con:
            con.execute("DELETE FROM uploads WHERE julianday(created_at) < julianday('now', '-1 day')")
            con.execute('INSERT INTO uploads VALUES(?,?,?)', (upload_id, now(), json.dumps(pages, ensure_ascii=False)))
        return {'upload_id': upload_id, 'pages': pages}

    @app.post('/api/dossiers', dependencies=[Depends(auth)])
    def deposit(body: Deposit):
        if not body.public_document:
            raise HTTPException(422, 'Seuls les rapports publics sans données personnelles sont acceptés.')
        with connection() as con:
            con.execute('BEGIN IMMEDIATE')
            row = con.execute('SELECT pages FROM uploads WHERE id=?', (body.upload_id,)).fetchone()
            if row is None:
                raise HTTPException(404, 'Import expiré ou déjà utilisé. Importez à nouveau le PDF.')
            pages = json.loads(row[0])
            selected = [p for p in pages if p['page_pdf'] in body.pages]
            if len(selected) != len(set(body.pages)) or any(len(p['text']) < 30 for p in selected):
                raise HTTPException(422, 'Sélectionnez des pages lisibles. Les pages sans texte sont à vérifier.')
            if sum(len(p['text']) for p in selected) > 40000:
                raise HTTPException(422, 'Sélectionnez un extrait plus court (40 000 caractères maximum).')
            report_id = uuid.uuid4().hex
            source = {'report_id': report_id, 'title': body.title, 'organisation': body.organisation,
                      'report_date': body.report_date, 'references': body.reference, 'project': body.project,
                      'locality': body.locality, 'sector': body.sector, 'period': body.period,
                      'url': str(body.url), 'passages': selected, 'facts': [], 'langue': 'fr',
                      'passages_par_champ': {f: [p['id'] for p in selected] for f in FIELDS},
                      'citations': {f: [[]] for f in FIELDS}}
            content = {f: 'À rédiger.' for f in FIELDS}
            con.execute('INSERT INTO versions VALUES(NULL,?,?,?,?,?,?,?,?)',
                        (now(), 'rédaction manuelle — aucune génération IA effectuée', prompt, '{}',
                         json.dumps(content, ensure_ascii=False), 'Rapport importé. Rédiger puis relire avant publication.',
                         json.dumps(source, ensure_ascii=False), json.dumps(check(source, content))))
            con.execute('DELETE FROM uploads WHERE id=?', (body.upload_id,))
        return {'report_id': report_id}

    app.mount('/static', StaticFiles(directory=ROOT / 'app/static'), name='static')
    return app

app = create_app()
