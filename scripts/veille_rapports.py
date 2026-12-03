"""Cherche sur ReliefWeb les évaluations publiées sur la Côte d'Ivoire qui ne sont pas encore au catalogue.

    python -m scripts.veille_rapports                      # liste des candidats à l'écran
    python -m scripts.veille_rapports --depuis 2022-01-01  # seulement les rapports publiés depuis cette date
    python -m scripts.veille_rapports --json candidats.json

L'API ReliefWeb exige un nom d'application approuvé (gratuit, demandé à ReliefWeb :
https://apidoc.reliefweb.int/#appname). Le placer dans RELIEFWEB_APPNAME (fichier .env) ou
le passer avec --appname.

Le script ne modifie jamais le catalogue. Il propose des candidats avec une notice
pré-remplie ; une personne décide d'ajouter ou non chaque rapport, en suivant le skill
« ajouter-un-rapport » (description, catégories et zones restent à écrire à la main).
"""
import argparse
import json
import os
import re
import sys
import time
import unicodedata
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / 'corpus/catalogue.json'
API = 'https://api.reliefweb.int/v2/reports'
PAR_PAGE = 100
FORMATS = ['Evaluation and Lessons Learned']
CHAMPS = ['title', 'date.original', 'date.created', 'source.shortname', 'source.name', 'url_alias',
          'file.url', 'file.mimetype', 'language.code', 'format.name']
ORGANISATIONS = {'WFP': 'PAM', 'UNICEF': 'UNICEF', 'UNCT Côte d\'Ivoire': 'Nations Unies', 'UN RC Côte d\'Ivoire': 'Nations Unies'}
LANGUES = {'fr': 'Français', 'en': 'Anglais'}


class AppnameManquant(Exception):
    pass


def requete(pays, depuis, formats, offset):
    conditions = [{'field': 'primary_country.iso3', 'value': pays},
                  {'field': 'format.name', 'value': formats, 'operator': 'OR'}]
    if depuis:
        conditions.append({'field': 'date.original', 'value': {'from': f'{depuis}T00:00:00+00:00'}})
    return {'filter': {'operator': 'AND', 'conditions': conditions},
            'fields': {'include': CHAMPS}, 'sort': ['date.original:desc', 'id:desc'],
            'limit': PAR_PAGE, 'offset': offset, 'slim': 1}


def chercher(client, appname, pays='CIV', depuis=None, formats=FORMATS, pause=1.0):
    """Toutes les pages de résultats ReliefWeb, une requête par page."""
    rapports, offset = [], 0
    while True:
        reponse = client.post(API, params={'appname': appname}, json=requete(pays, depuis, formats, offset))
        if reponse.status_code in (400, 403):
            raise AppnameManquant(reponse.json().get('error', {}).get('message', reponse.text))
        reponse.raise_for_status()
        page = reponse.json()
        rapports += [{'id': d['id'], **d.get('fields', {})} for d in page.get('data', [])]
        offset += page.get('count', 0)
        if not page.get('count') or offset >= page.get('totalCount', 0):
            return rapports
        time.sleep(pause)  # politesse envers l'API


def simplifier(texte):
    """Titre ramené à ses lettres et chiffres, sans accents ni casse, pour repérer les doublons."""
    sans_accents = unicodedata.normalize('NFKD', texte).encode('ascii', 'ignore').decode()
    return re.sub(r'[^a-z0-9]+', ' ', sans_accents.lower()).strip()


def sans_parametres(url):
    return url.split('?')[0].split('#')[0].rstrip('/').lower()


def deja_connu(rapport, catalogue):
    urls = {sans_parametres(u) for r in catalogue for u in (r.get('source_url'), r.get('pdf_url')) if u}
    titres = {simplifier(r['title']) for r in catalogue}
    siennes = [rapport.get('url_alias')] + [f.get('url') for f in rapport.get('file', [])]
    return any(u and sans_parametres(u) in urls for u in siennes) or simplifier(rapport.get('title', '')) in titres


def identifiant(organisation, annee, titre, pris):
    mots = [m for m in simplifier(titre).split() if len(m) > 3][:4]
    base = '-'.join([simplifier(organisation).replace(' ', '-')] + mots + ([str(annee)] if annee else []))
    candidat, n = base, 2
    while candidat in pris:
        candidat, n = f'{base}-{n}', n + 1
    return candidat


def notice(rapport, pris):
    """Brouillon de notice au format du catalogue. Les champs vides sont à remplir à la main."""
    sources = rapport.get('source', [])
    sigle = sources[0].get('shortname') or sources[0].get('name') if sources else None
    organisation = ORGANISATIONS.get(sigle or '', sigle or '')
    date = (rapport.get('date') or {}).get('original') or (rapport.get('date') or {}).get('created') or ''
    annee = int(date[:4]) if date[:4].isdigit() else None
    pdf = next((f['url'] for f in rapport.get('file', []) if f.get('mimetype') == 'application/pdf'), None)
    langues = [LANGUES.get(l['code'], l['code']) for l in rapport.get('language', []) if l.get('code')]
    return {
        'id': identifiant(organisation, annee, rapport.get('title', ''), pris),
        'title': rapport.get('title', ''),
        'organisation': organisation,
        'year': annee,
        'year_note': f'Publié le {date[:10]} selon ReliefWeb' if date else None,
        'period': None,
        'type': 'Évaluation',
        'categories': [],
        'zones': ['Côte d’Ivoire'],
        'source_url': rapport.get('url_alias'),
        'description': '',
        'language': ', '.join(langues) or None,
        'pdf_url': pdf,
        'checked_on': None,
        'summary_key': None,
    }


def candidats(rapports, catalogue):
    pris = {r['id'] for r in catalogue}
    resultat = []
    for rapport in rapports:
        if deja_connu(rapport, catalogue):
            continue
        n = notice(rapport, pris)
        pris.add(n['id'])
        resultat.append({'reliefweb_id': rapport['id'], 'notice': n})
    return resultat


def afficher(trouves, nouveaux):
    for c in nouveaux:
        n = c['notice']
        print(f"• {n['year'] or '—'} · {n['organisation'] or '?'} · {n['title']}")
        print(f"  {n['source_url'] or 'pas de page'}")
        if n['pdf_url']:
            print(f"  PDF : {n['pdf_url']}")
    print(f"\n{len(trouves)} évaluation(s) trouvée(s) sur ReliefWeb, {len(nouveaux)} absente(s) du catalogue.")
    if nouveaux:
        print('Rien n’est ajouté automatiquement : vérifier chaque rapport puis suivre le skill « ajouter-un-rapport ».')


def lire_env(nom):
    """RELIEFWEB_APPNAME peut venir de l'environnement ou du fichier .env, comme le reste de la configuration."""
    if os.environ.get(nom):
        return os.environ[nom]
    env = ROOT / '.env'
    if env.exists():
        for ligne in env.read_text(encoding='utf-8').splitlines():
            cle, _, valeur = ligne.partition('=')
            if cle.strip() == nom:
                return valeur.strip().strip('"\'')
    return None


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    options = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    options.add_argument('--appname', help='nom d’application approuvé par ReliefWeb (sinon RELIEFWEB_APPNAME)')
    options.add_argument('--depuis', help='date AAAA-MM-JJ : seulement les rapports publiés depuis')
    options.add_argument('--pays', default='CIV', help='code ISO3 du pays (CIV par défaut)')
    options.add_argument('--json', type=Path, help='enregistre les candidats et leur notice pré-remplie dans ce fichier')
    options.add_argument('--pause', type=float, default=1.0, help='secondes entre deux pages (1 par défaut)')
    args = options.parse_args(argv)

    appname = args.appname or lire_env('RELIEFWEB_APPNAME')
    if not appname:
        print('Il manque le nom d’application ReliefWeb. Le demander (gratuit) sur '
              'https://apidoc.reliefweb.int/#appname, puis ajouter RELIEFWEB_APPNAME=… au fichier .env.')
        return 2
    catalogue = json.loads(CATALOGUE.read_text(encoding='utf-8'))
    try:
        with httpx.Client(timeout=30, headers={'User-Agent': 'veille-rapports/1.0'}) as client:
            trouves = chercher(client, appname, args.pays, args.depuis, pause=args.pause)
    except AppnameManquant as erreur:
        print(f'ReliefWeb refuse le nom d’application « {appname} » : {erreur}')
        return 2
    except httpx.HTTPError as erreur:
        print(f'ReliefWeb ne répond pas ({type(erreur).__name__}). Réessayer plus tard.')
        return 1
    nouveaux = candidats(trouves, catalogue)
    afficher(trouves, nouveaux)
    if args.json:
        args.json.write_text(json.dumps(nouveaux, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return 0


if __name__ == '__main__':
    sys.exit(main())
