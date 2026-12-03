"""Prototype de relecture : aucune fiche publique sans validation explicite."""
import csv
from contextlib import contextmanager
import hashlib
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
from fastapi import Depends, FastAPI, Header, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, ConfigDict

from app.nombres import numbers

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / '.env')
# Les six parties de la fiche (annexe 10). Les versions plus anciennes n'en ont que quatre.
FIELDS = ('resultat', 'contexte', 'chiffres', 'limites', 'recommandations', 'contact')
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
    # Vides seulement dans les versions antérieures au prompt v2 : la publication les exige.
    contexte: str = Field(default='', max_length=5000)
    contact: str = Field(default='', max_length=5000)

class FicheIA(BaseModel):
    model_config = ConfigDict(extra='forbid')
    resultat: str = Field(min_length=10, max_length=5000)
    contexte: str = Field(min_length=5, max_length=5000)
    chiffres: str = Field(min_length=5, max_length=5000)
    limites: str = Field(min_length=5, max_length=5000)
    recommandations: str = Field(min_length=5, max_length=5000)
    contact: str = Field(min_length=5, max_length=5000)

class LigneTrace(BaseModel):
    element: str
    passage: str
    reformulation: str
    a_verifier: str = ''

class Generation(BaseModel):
    """Réponse attendue du prompt v2 : la fiche et, à part, la traçabilité pour le relecteur."""
    statut: str
    fiche: FicheIA
    reperes: dict[Literal[FIELDS], list[str]]
    tracabilite: list[LigneTrace] = Field(min_length=1)
    ambiguites: list[str] = []

NOMS = {'resultat': 'résultat', 'contexte': 'programme', 'chiffres': 'chiffres', 'limites': 'attention',
        'recommandations': 'conseils', 'contact': 'responsables'}

def parties_manquantes(content):
    return [f for f in FIELDS if len((content.get(f) or '').strip()) < 5]

class Edit(BaseModel):
    content: Content
    correction: str = Field(min_length=5, max_length=3000)

class Review(BaseModel):
    pseudonyme: str = Field(min_length=2, max_length=60, pattern=r'^[\w -]+$')
    chiffres: int = Field(ge=0, le=2)
    constats: int = Field(ge=0, le=2)
    recommandations: int = Field(ge=0, le=2)
    erreurs_graves: list[Literal['chiffre modifié', 'constat inversé', 'recommandation inventée', 'autre erreur grave']] = []
    justification_nombres: str = Field(default='', max_length=3000)
    confirmation_sources: bool
    decision: Literal['publier', 'refuser']

class Retrait(BaseModel):
    pseudonyme: str = Field(min_length=2, max_length=60, pattern=r'^[\w -]+$')
    motif: str = Field(min_length=20, max_length=3000)
    fiche: str = Field(default='cantines', max_length=60)


FICHE_DEFAUT = 'cantines'


def charger_fiches():
    """Une fiche par rapport du catalogue qui a un `summary_key` ; ses passages sont dans corpus/{clé}.json."""
    fiches = {}
    for rapport in json.loads((ROOT / 'corpus/catalogue.json').read_text(encoding='utf-8')):
        cle = rapport.get('summary_key')
        if cle:
            fiches[cle] = {'rapport': rapport, 'source': json.loads((ROOT / f'corpus/{cle}.json').read_text(encoding='utf-8'))}
    return fiches


SCHEMA = """CREATE TABLE IF NOT EXISTS versions (
    id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, model TEXT NOT NULL,
    prompt TEXT NOT NULL, raw TEXT NOT NULL, content TEXT NOT NULL,
    correction TEXT NOT NULL, source TEXT NOT NULL, checks TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS reviews (id INTEGER PRIMARY KEY, version_id INTEGER NOT NULL,
    created_at TEXT NOT NULL, payload TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS publications (fiche TEXT PRIMARY KEY, version_id INTEGER NOT NULL);
    CREATE TABLE IF NOT EXISTS retraits (id INTEGER PRIMARY KEY, version_id INTEGER NOT NULL,
    created_at TEXT NOT NULL, payload TEXT NOT NULL);"""


def create_app(db_path=None):
    app = FastAPI(title='Clair_Eval', docs_url=None, redoc_url=None, openapi_url=None)
    path = Path(db_path or os.getenv('DATABASE_PATH', ROOT / 'data/clair_eval.sqlite'))
    path.parent.mkdir(parents=True, exist_ok=True)
    fiches = charger_fiches()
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

    def colonnes(con, table):
        return {r[1] for r in con.execute(f'PRAGMA table_info({table})')}

    def ajouter_version(con, fiche, model, prompt_, raw, content, correction, source, checks):
        return con.execute('INSERT INTO versions(created_at, model, prompt, raw, content, correction, source, checks, fiche) VALUES(?,?,?,?,?,?,?,?,?)',
            (now(), model, prompt_, raw, json.dumps(content, ensure_ascii=False), correction,
             json.dumps(source, ensure_ascii=False), json.dumps(checks), fiche)).lastrowid

    with connection() as con:
        con.executescript(SCHEMA)
        # Bases créées quand l'application ne gérait qu'une fiche : tout y appartient à « cantines ».
        for table in ('versions', 'retraits'):
            if 'fiche' not in colonnes(con, table):
                con.execute(f"ALTER TABLE {table} ADD COLUMN fiche TEXT NOT NULL DEFAULT '{FICHE_DEFAUT}'")
        if con.execute("SELECT name FROM sqlite_master WHERE name='publication'").fetchone():
            ancienne = con.execute('SELECT version_id FROM publication WHERE id=1').fetchone()
            if ancienne:
                con.execute('INSERT OR IGNORE INTO publications VALUES(?,?)', (FICHE_DEFAUT, ancienne[0]))
            con.execute('DROP TABLE publication')
        for cle, f in fiches.items():
            if con.execute('SELECT id FROM versions WHERE fiche=? LIMIT 1', (cle,)).fetchone():
                continue
            source, origine = f['source'], f['source'].get('brouillon_origine', {})
            content = source['brouillon']
            ajouter_version(con, cle,
                origine.get('modele', 'brouillon préparé hors application avec des outils d’IA (Codex, puis Claude) — sans appel API'),
                prompt if origine.get('prompt') == 'v2' else 'Aucun prompt enregistré : brouillon rédigé hors application, sans appel API.',
                json.dumps(origine.get('brut', content), ensure_ascii=False), content, 'Proposition initiale, non relue.',
                source, check(source, content))

    def auth(authorization: str = Header(default='')):
        if open_prototype():
            return
        token = os.getenv('REVIEW_TOKEN', '')
        if not token:
            raise HTTPException(503, 'Configurer REVIEW_TOKEN pour activer la relecture.')
        if not hmac.compare_digest(authorization, 'Bearer ' + token):
            raise HTTPException(401, 'Clé de relecture incorrecte.')

    def fiche_connue(cle):
        if cle not in fiches:
            raise HTTPException(404, 'Fiche introuvable.')
        return fiches[cle]

    def control_source(saved, cle):
        # Mêmes passages : utiliser les emplacements attendus du corpus actuel.
        actuelle = fiches[cle]['source'] if cle in fiches else saved
        return actuelle if saved['passages'] == actuelle['passages'] else saved

    def get_version(con, vid):
        row = con.execute('SELECT * FROM versions WHERE id=?', (vid,)).fetchone()
        if row is None:
            raise HTTPException(404, 'Version introuvable.')
        d = dict(row)
        for k in ('content', 'source', 'checks'):
            d[k] = json.loads(d[k])
        if d['checks'].get('version') != CHECK_VERSION:
            # Ancien contrôle : recalculer sans modifier la ligne enregistrée.
            d['checks'] = check(control_source(d['source'], d['fiche']), d['content']) | {'controle_initial': d['checks']}
        return d

    def derniere(con, cle):
        return con.execute('SELECT MAX(id) FROM versions WHERE fiche=?', (cle,)).fetchone()[0]

    def publiee(con, cle):
        row = con.execute('SELECT version_id FROM publications WHERE fiche=?', (cle,)).fetchone()
        return row[0] if row else None

    def reutilisation(cle):
        return fiches[cle]['rapport'].get('reutilisation') or {'statut': 'a_verifier'}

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

    @app.get('/comment-ca-marche')
    def methode():
        return FileResponse(ROOT / 'app/static/methode.html')

    @app.get('/f/{cle}')
    def page_fiche(cle: str):
        fiche_connue(cle)
        return FileResponse(ROOT / 'app/static/index.html')

    def catalogue_data():
        reports = json.loads((ROOT / 'corpus/catalogue.json').read_text(encoding='utf-8'))
        with connection() as con:
            en_ligne = {r[0] for r in con.execute('SELECT fiche FROM publications')}
        for report in reports:
            cle = report['summary_key']
            report['summary_status'] = ('available' if cle in en_ligne else 'pending') if cle else 'unavailable'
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
    def published(fiche: str = FICHE_DEFAUT):
        f = fiche_connue(fiche)
        with connection() as con:
            vid = publiee(con, fiche)
            if not vid:
                # Sans publication, un retrait est forcément le dernier événement de la fiche : le dire au public.
                retrait = con.execute('SELECT created_at FROM retraits WHERE fiche=? ORDER BY id DESC LIMIT 1', (fiche,)).fetchone()
                if retrait:
                    return {'published': False, 'retiree': {'date': retrait[0], 'rapport': f['source']['url']}}
                return {'published': False}
            v = get_version(con, vid)
            reference = control_source(v['source'], fiche)
            return {'published': True, 'version': v['id'], 'content': v['content'],
                    'source': {k: reference[k] for k in ('title', 'url', 'period', 'references')} | {
                        'report_date': reference.get('report_date'), 'emetteur': f['rapport'].get('organisation'),
                        'nature': reference.get('nature'),
                        'passages': [{k: p[k] for k in ('id', 'page_pdf', 'section', 'text')} for p in reference['passages']],
                        'passages_par_champ': reference.get('passages_par_champ')},
                    'mention': 'relue par une personne'}

    @app.get('/api/fiches', dependencies=[Depends(auth)])
    def liste_fiches():
        with connection() as con:
            return {'fiches': [{'cle': cle, 'titre': f['source']['title'], 'organisation': f['rapport'].get('organisation'),
                                'version': derniere(con, cle), 'publiee': publiee(con, cle),
                                'reutilisation': reutilisation(cle)} for cle, f in fiches.items()]}

    def journal(con, cle=None):
        filtre, args = ('WHERE fiche=?', (cle,)) if cle else ('', ())
        ids = [r[0] for r in con.execute(f'SELECT id FROM versions {filtre} ORDER BY id DESC', args)]
        return {'versions': [get_version(con, i) for i in ids],
                'reviews': [dict(r) | {'payload': json.loads(r['payload'])} for r in con.execute('SELECT * FROM reviews ORDER BY id DESC') if r['version_id'] in ids],
                'retraits': [dict(r) | {'payload': json.loads(r['payload'])} for r in con.execute(f'SELECT * FROM retraits {filtre} ORDER BY id DESC', args)]}

    @app.get('/api/atelier', dependencies=[Depends(auth)])
    def atelier(fiche: str = FICHE_DEFAUT):
        f = fiche_connue(fiche)
        with connection() as con:
            return journal(con, fiche) | {'fiche': fiche, 'published_version': publiee(con, fiche),
                                           'reutilisation': reutilisation(fiche),
                                           'passages_par_champ': f['source'].get('passages_par_champ'),
                                           # Pour compléter une ancienne version : le relecteur décide de le reprendre.
                                           'brouillon_propose': f['source']['brouillon']}

    @app.post('/api/versions/{vid}/corriger', dependencies=[Depends(auth)])
    def edit(vid: int, body: Edit):
        with connection() as con:
            con.execute('BEGIN IMMEDIATE')
            old = get_version(con, vid)
            if vid != derniere(con, old['fiche']):
                raise HTTPException(409, 'Une version plus récente existe. Rechargez l’atelier.')
            content = body.content.model_dump()
            reference = control_source(old['source'], old['fiche'])
            return {'version': ajouter_version(con, old['fiche'], old['model'], old['prompt'], old['raw'], content,
                                               body.correction, reference, check(reference, content))}

    @app.post('/api/versions/{vid}/relire', dependencies=[Depends(auth)])
    def review(vid: int, body: Review):
        with connection() as con:
            con.execute('BEGIN IMMEDIATE')
            v = get_version(con, vid)
            if vid != derniere(con, v['fiche']):
                raise HTTPException(409, 'Relisez la dernière version.')
            if body.decision == 'publier':
                if reutilisation(v['fiche'])['statut'] == 'permission_requise':
                    raise HTTPException(422, 'Publication bloquée : l’organisme exige une autorisation pour reproduire ce rapport. Obtenez-la, puis notez-la dans le catalogue.')
                if manquantes := parties_manquantes(v['content']):
                    raise HTTPException(422, 'Publication bloquée : la fiche doit avoir ses six parties. Complétez : ' + ', '.join(NOMS[f] for f in manquantes) + '.')
                if body.erreurs_graves or min(body.chiffres, body.constats, body.recommandations) < 2 or not body.confirmation_sources:
                    raise HTTPException(422, 'Publication bloquée : sources confirmées, trois notes de 2 et aucune erreur grave requises.')
                if has_anomaly(v['checks']) and len(body.justification_nombres.strip()) < 20:
                    raise HTTPException(422, 'Justifiez précisément chaque anomalie numérique (20 caractères minimum).')
                con.execute('INSERT INTO publications VALUES(?,?) ON CONFLICT(fiche) DO UPDATE SET version_id=excluded.version_id', (v['fiche'], vid))
            con.execute('INSERT INTO reviews VALUES(NULL,?,?,?)', (vid, now(), body.model_dump_json()))
            return {'decision': body.decision, 'version': vid}

    @app.post('/api/retirer', dependencies=[Depends(auth)])
    def withdraw(body: Retrait):
        # Retirer ne supprime rien : la version et ses relectures restent au journal.
        fiche_connue(body.fiche)
        with connection() as con:
            con.execute('BEGIN IMMEDIATE')
            vid = publiee(con, body.fiche)
            if not vid:
                raise HTTPException(409, 'Aucune fiche n’est publiée.')
            con.execute('DELETE FROM publications WHERE fiche=?', (body.fiche,))
            con.execute('INSERT INTO retraits(version_id, created_at, payload, fiche) VALUES(?,?,?,?)',
                        (vid, now(), body.model_dump_json(exclude={'fiche'}), body.fiche))
            return {'retiree': vid}

    def demande(f):
        # Informations de l'opérateur (annexe 10) : jamais les questions ni les réponses du test d'évaluation.
        source = f['source']
        return {'document': {'titre': source['title'], 'emetteur': f['rapport'].get('organisation'),
                             'nature': source.get('nature'), 'date': source.get('report_date'),
                             'reference': source['references'], 'lien': source['url'], 'empreinte_sha256': source.get('sha256_pdf')},
                'public': 'Citoyens de Côte d’Ivoire non spécialistes des évaluations',
                'langue': 'français', 'support': 'page web lue surtout sur téléphone',
                'longueur': 'quelques phrases courtes par partie', 'glossaire': [],
                'passages': [{k: p[k] for k in ('id', 'section', 'page_pdf', 'page_imprimee', 'text')} for p in source['passages']]}

    @app.post('/api/generer', dependencies=[Depends(auth)])
    async def generate(fiche: str = FICHE_DEFAUT):
        f = fiche_connue(fiche)
        source = f['source']
        key, model = os.getenv('LLM_API_KEY'), os.getenv('LLM_MODEL')
        if not key or not model:
            raise HTTPException(503, 'Aucun fournisseur configuré. Le brouillon existant reste utilisable.')
        try:
            async with httpx.AsyncClient(timeout=30) as client:
                response = await client.post(os.getenv('LLM_BASE_URL', 'https://api.openai.com/v1').rstrip('/') + '/chat/completions',
                    headers={'Authorization': 'Bearer ' + key}, json={'model': model, 'store': False,
                    'messages': [{'role': 'system', 'content': prompt}, {'role': 'user', 'content': json.dumps(demande(f), ensure_ascii=False)}],
                    'response_format': {'type': 'json_object'}})
                response.raise_for_status()
                raw = response.json()['choices'][0]['message']['content']
                sortie = Generation.model_validate_json(raw)
                content = sortie.fiche.model_dump()
        except (httpx.HTTPError, ValueError, KeyError, IndexError):
            raise HTTPException(502, 'La génération a échoué ou son format est invalide. Aucun brouillon ajouté.')
        connus = {p['id'] for p in source['passages']}
        inventes = sorted({i for ids in sortie.reperes.values() for i in ids} - connus)
        if inventes:
            raise HTTPException(502, 'La génération cite des passages qui n’existent pas (' + ', '.join(inventes) + '). Aucun brouillon ajouté.')
        with connection() as con:
            return {'version': ajouter_version(con, fiche, model, prompt, raw, content, 'Nouvelle proposition API, à relire.',
                                               source, check(source, content))}

    @app.get('/api/export', dependencies=[Depends(auth)])
    def export(format: Literal['json', 'csv'] = 'json'):
        with connection() as con:
            data = journal(con) | {'publications': {r[0]: r[1] for r in con.execute('SELECT fiche, version_id FROM publications')}}
        if format == 'json':
            return Response(json.dumps(data, ensure_ascii=False, indent=2), media_type='application/json', headers={'Content-Disposition': 'attachment; filename="journal.json"'})
        out = io.StringIO()
        writer = csv.writer(out)
        writer.writerow(['fiche', 'version', 'date', 'modele', 'prompt', 'brut', 'corrections', 'final', 'source', 'controles', 'relectures', 'retraits'])
        for v in data['versions']:
            vals = [v['fiche'], v['id'], v['created_at'], v['model'], v['prompt'], v['raw'], v['correction'], v['content'], v['source'], v['checks'], [r for r in data['reviews'] if r['version_id'] == v['id']], [r for r in data['retraits'] if r['version_id'] == v['id']]]
            # Neutraliser les formules de tableur dans les exports CSV.
            texts = [json.dumps(x, ensure_ascii=False) if isinstance(x, (dict,list)) else str(x) for x in vals]
            writer.writerow(["'" + x if x.lstrip().startswith(('=', '+', '-', '@')) else x for x in texts])
        return Response('﻿' + out.getvalue(), media_type='text/csv', headers={'Content-Disposition': 'attachment; filename="journal.csv"'})

    app.mount('/static', StaticFiles(directory=ROOT / 'app/static'), name='static')
    return app

app = create_app()
