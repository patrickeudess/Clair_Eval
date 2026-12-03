"""Vérifie que les liens officiels du catalogue répondent toujours.

    python -m scripts.verifier_liens                  # rapport à l'écran
    python -m scripts.verifier_liens --mettre-a-jour  # + date checked_on des rapports dont tous les liens sont bons
    python -m scripts.verifier_liens --empreinte      # + compare le PDF de la fiche à son sha256_pdf
    python -m scripts.verifier_liens --json rapport.json

Trois états : « ok », « casse » (404 ou 410 : la page a disparu) et « a_verifier »
(site qui bloque les robots, erreur passagère, réseau). Seul « casse » donne un code de
sortie non nul : un blocage ou une panne ne prouve pas qu'un lien est mort.
Rien n'est modifié sans --mettre-a-jour, et jamais le statut d'une fiche.
"""
import argparse
import hashlib
import json
import sys
import time
from datetime import date
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
CATALOGUE = ROOT / 'corpus/catalogue.json'
CORPUS = ROOT / 'corpus/cantines.json'
# Nom de client générique ; une adresse de contact peut y être ajoutée par l'équipe.
ENTETES = {'User-Agent': 'Mozilla/5.0 (compatible; verificateur-liens/1.0)', 'Accept': '*/*'}
# Certains serveurs refusent HEAD : on retente alors une vraie lecture, sans télécharger le corps.
RETENTER_EN_GET = {400, 403, 405, 406, 501}
CASSE = {404, 410}


def classer(code):
    if 200 <= code < 300:
        return 'ok'
    return 'casse' if code in CASSE else 'a_verifier'


def verifier_url(client, url):
    try:
        reponse = client.head(url, headers=ENTETES)
        if reponse.status_code in RETENTER_EN_GET:
            with client.stream('GET', url, headers=ENTETES) as flux:
                reponse = flux
        finale = str(reponse.url)
        return {'url': url, 'etat': classer(reponse.status_code), 'code': reponse.status_code,
                'finale': finale if finale != url else None}
    except httpx.HTTPError as erreur:
        return {'url': url, 'etat': 'a_verifier', 'code': None, 'finale': None,
                'detail': type(erreur).__name__ + (f' : {erreur}' if str(erreur) else '')}


def verifier_catalogue(rapports, client, pause=1.0):
    resultats = []
    for i, rapport in enumerate(rapports):
        liens = []
        for url in filter(None, (rapport.get('source_url'), rapport.get('pdf_url'))):
            if liens or i:
                time.sleep(pause)  # politesse envers les sites des organismes
            liens.append(verifier_url(client, url))
        resultats.append({'id': rapport['id'], 'liens': liens, 'ok': all(l['etat'] == 'ok' for l in liens)})
    return resultats


def mettre_a_jour(rapports, resultats, aujourdhui):
    bons = {r['id'] for r in resultats if r['ok']}
    for rapport in rapports:
        if rapport['id'] in bons:
            rapport['checked_on'] = aujourdhui
    return [r['id'] for r in rapports if r['id'] in bons]


def ecrire_catalogue(chemin, rapports):
    chemin.write_text(json.dumps(rapports, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def empreinte(client, url):
    somme = hashlib.sha256()
    with client.stream('GET', url, headers=ENTETES) as flux:
        flux.raise_for_status()
        for morceau in flux.iter_bytes():
            somme.update(morceau)
    return somme.hexdigest()


def code_sortie(resultats):
    return int(any(l['etat'] == 'casse' for r in resultats for l in r['liens']))


SYMBOLES = {'ok': 'OK      ', 'casse': 'CASSÉ   ', 'a_verifier': 'À VOIR  '}


def afficher(resultats):
    for r in resultats:
        for l in r['liens']:
            ligne = f"{SYMBOLES[l['etat']]} {r['id']:<30} {l['code'] or '—'}  {l['url']}"
            if l.get('finale'):
                ligne += f"\n{'':9}{'':30} → redirigé vers {l['finale']}"
            if l.get('detail'):
                ligne += f"\n{'':9}{'':30} {l['detail']}"
            print(ligne)
    tous = [l for r in resultats for l in r['liens']]
    compte = {e: sum(l['etat'] == e for l in tous) for e in SYMBOLES}
    print(f"\n{len(tous)} liens : {compte['ok']} bons, {compte['casse']} cassés, {compte['a_verifier']} à vérifier à la main.")


def main(argv=None):
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    options = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    options.add_argument('--mettre-a-jour', action='store_true', help='écrit la date du jour dans checked_on quand tous les liens du rapport sont bons')
    options.add_argument('--empreinte', action='store_true', help='télécharge le PDF de la fiche et compare son sha256')
    options.add_argument('--json', type=Path, help='enregistre le résultat détaillé dans ce fichier')
    options.add_argument('--pause', type=float, default=1.0, help='secondes entre deux requêtes (1 par défaut)')
    args = options.parse_args(argv)

    rapports = json.loads(CATALOGUE.read_text(encoding='utf-8'))
    with httpx.Client(follow_redirects=True, timeout=20) as client:
        resultats = verifier_catalogue(rapports, client, args.pause)
        afficher(resultats)
        if args.empreinte:
            corpus = json.loads(CORPUS.read_text(encoding='utf-8'))
            try:
                trouvee = empreinte(client, corpus['url'])
                pareil = trouvee == corpus['sha256_pdf']
                print('\nPDF de la fiche : ' + ('identique au document relu.' if pareil else
                      'DIFFÉRENT du document relu. Le rapport a peut-être été remplacé : relire la fiche avant de la garder publiée.'))
                resultats.append({'id': 'empreinte-pdf-fiche', 'identique': pareil, 'trouvee': trouvee, 'attendue': corpus['sha256_pdf'], 'liens': []})
            except httpx.HTTPError as erreur:
                print(f'\nPDF de la fiche : téléchargement impossible ({type(erreur).__name__}). À vérifier à la main.')
    if args.mettre_a_jour:
        modifies = mettre_a_jour(rapports, resultats, date.today().isoformat())
        ecrire_catalogue(CATALOGUE, rapports)
        print(f'\nDate de vérification mise à jour pour {len(modifies)} rapport(s).')
    if args.json:
        args.json.write_text(json.dumps(resultats, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return code_sortie(resultats)


if __name__ == '__main__':
    sys.exit(main())
