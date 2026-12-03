"""Veille ReliefWeb : testée sans réseau, avec de fausses réponses de l'API."""
import json

import httpx

from scripts import veille_rapports as vr

CATALOGUE = [
    {'id': 'cantines-2025', 'title': 'Cantines scolaires : évaluation à mi-parcours',
     'source_url': 'https://www.wfp.org/publications/cantines', 'pdf_url': 'https://wfp.tind.io/r.pdf?registerDownload=1'},
]


def rapport(id_, titre, alias=None, fichiers=(), source='WFP', date='2025-04-10T00:00:00+00:00', langue='fr'):
    return {'id': id_, 'fields': {
        'title': titre, 'url_alias': alias, 'date': {'original': date},
        'source': [{'shortname': source, 'name': source}], 'language': [{'code': langue}],
        'file': [{'url': u, 'mimetype': 'application/pdf'} for u in fichiers]}}


def plat(r):
    """Un rapport tel que chercher() le rend : l'id avec ses champs."""
    return {'id': r['id'], **r['fields']}


def api(pages, corps=None, code=200):
    """pages : listes de rapports renvoyées l'une après l'autre. corps collecte les requêtes."""
    total = sum(len(p) for p in pages)

    def repondre(request):
        if corps is not None:
            corps.append((dict(request.url.params), json.loads(request.content)))
        if code != 200:
            return httpx.Response(code, json={'error': {'message': 'You are not using an approved appname.'}})
        page = pages[json.loads(request.content)['offset'] // vr.PAR_PAGE] if pages else []
        return httpx.Response(200, json={'totalCount': total, 'count': len(page), 'data': page})
    return httpx.Client(transport=httpx.MockTransport(repondre))


def test_la_requete_cible_les_evaluations_du_pays_et_porte_l_appname():
    corps = []
    vr.chercher(api([[]], corps), 'mon-app', depuis='2022-01-01', pause=0)
    params, requete = corps[0]
    assert params == {'appname': 'mon-app'}
    conditions = requete['filter']['conditions']
    assert {'field': 'primary_country.iso3', 'value': 'CIV'} in conditions
    assert {'field': 'format.name', 'value': vr.FORMATS, 'operator': 'OR'} in conditions
    assert {'field': 'date.original', 'value': {'from': '2022-01-01T00:00:00+00:00'}} in conditions


def test_toutes_les_pages_sont_lues():
    pages = [[rapport(i, f'R{i}') for i in range(vr.PAR_PAGE)], [rapport(999, 'Dernier')]]
    corps = []
    trouves = vr.chercher(api(pages, corps), 'app', pause=0)
    assert len(trouves) == vr.PAR_PAGE + 1
    assert [r['offset'] for _, r in corps] == [0, vr.PAR_PAGE]


def test_un_appname_refuse_est_signale_clairement():
    try:
        vr.chercher(api([], code=403), 'inconnu', pause=0)
    except vr.AppnameManquant as erreur:
        assert 'approved appname' in str(erreur)
    else:
        raise AssertionError('un 403 doit lever AppnameManquant')


def test_les_rapports_deja_au_catalogue_sont_ecartes():
    connus = [
        rapport(1, 'Autre titre', alias='https://www.wfp.org/publications/cantines/'),  # même page
        rapport(2, 'Autre titre', fichiers=['https://wfp.tind.io/r.pdf']),  # même PDF, sans paramètres
        rapport(3, 'CANTINES SCOLAIRES – Evaluation a mi-parcours'),  # même titre, casse et accents près
    ]
    nouveau = rapport(4, 'Évaluation de la résilience au nord', alias='https://reliefweb.int/report/x')
    resultat = vr.candidats([plat(r) for r in connus + [nouveau]], CATALOGUE)
    assert [c['reliefweb_id'] for c in resultat] == [4]


def test_la_notice_est_pre_remplie_au_format_du_catalogue():
    brut = rapport(7, 'Évaluation de la résilience au nord', alias='https://reliefweb.int/report/x',
                   fichiers=['https://reliefweb.int/x.pdf'])
    [c] = vr.candidats([plat(brut)], CATALOGUE)
    n = c['notice']
    assert set(n) == {'id', 'title', 'organisation', 'year', 'year_note', 'period', 'type', 'categories', 'zones',
                      'source_url', 'description', 'language', 'pdf_url', 'checked_on', 'summary_key'}
    assert n['organisation'] == 'PAM' and n['year'] == 2025 and n['language'] == 'Français'
    assert n['zones'] == ['Côte d’Ivoire'] and n['summary_key'] is None and n['checked_on'] is None
    assert n['pdf_url'] == 'https://reliefweb.int/x.pdf' and n['source_url'] == 'https://reliefweb.int/report/x'
    assert n['id'] == 'pam-evaluation-resilience-nord-2025'


def test_les_identifiants_proposes_sont_uniques():
    deux = [{'id': i, 'title': 'Évaluation de la résilience au nord', 'date': {'original': '2025-01-01'},
             'source': [{'shortname': 'WFP'}]} for i in (1, 2)]
    ids = [c['notice']['id'] for c in vr.candidats(deux, [])]
    assert ids == ['pam-evaluation-resilience-nord-2025', 'pam-evaluation-resilience-nord-2025-2']


def test_sans_appname_le_script_explique_quoi_faire(monkeypatch, capsys, tmp_path):
    monkeypatch.delenv('RELIEFWEB_APPNAME', raising=False)
    monkeypatch.setattr(vr, 'ROOT', tmp_path)
    assert vr.main([]) == 2
    assert 'apidoc.reliefweb.int' in capsys.readouterr().out


def test_appname_lu_dans_le_fichier_env(monkeypatch, tmp_path):
    monkeypatch.delenv('RELIEFWEB_APPNAME', raising=False)
    (tmp_path / '.env').write_text('OPEN_PROTOTYPE=true\nRELIEFWEB_APPNAME="clair-eval-abc"\n', encoding='utf-8')
    monkeypatch.setattr(vr, 'ROOT', tmp_path)
    assert vr.lire_env('RELIEFWEB_APPNAME') == 'clair-eval-abc'
