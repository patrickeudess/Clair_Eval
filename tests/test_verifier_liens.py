"""Vérificateur de liens : testé sans réseau, avec de fausses réponses HTTP."""
import hashlib
import json

import httpx

from scripts import verifier_liens as vl


def client(routes, methodes=None):
    """routes : url -> code HTTP, ou exception à lever. methodes collecte les appels."""
    def repondre(request):
        if methodes is not None:
            methodes.append((request.method, str(request.url)))
        reponse = routes[str(request.url)]
        if isinstance(reponse, Exception):
            raise reponse
        if isinstance(reponse, tuple):  # redirection : (301, nouvelle adresse)
            return httpx.Response(reponse[0], headers={'location': reponse[1]})
        if isinstance(reponse, bytes):
            return httpx.Response(200, content=reponse)
        return httpx.Response(reponse)
    return httpx.Client(transport=httpx.MockTransport(repondre), follow_redirects=True)


def rapport(id_, source, pdf=None, checked_on='2026-12-01'):
    return {'id': id_, 'source_url': source, 'pdf_url': pdf, 'checked_on': checked_on}


def test_un_lien_qui_repond_est_bon():
    r = vl.verifier_url(client({'https://a.org/p': 200}), 'https://a.org/p')
    assert r['etat'] == 'ok' and r['code'] == 200


def test_une_page_disparue_est_cassee():
    for code in (404, 410):
        r = vl.verifier_url(client({'https://a.org/p': code}), 'https://a.org/p')
        assert r['etat'] == 'casse', code


def test_un_site_qui_bloque_ou_hoquette_est_a_verifier_a_la_main():
    for reponse in (403, 429, 500, 503, httpx.ConnectTimeout('lent'), httpx.ConnectError('dns')):
        r = vl.verifier_url(client({'https://a.org/p': reponse}), 'https://a.org/p')
        assert r['etat'] == 'a_verifier', reponse


def test_head_refuse_alors_get():
    appels = []

    def repondre(request):
        appels.append(request.method)
        return httpx.Response(405 if request.method == 'HEAD' else 200)
    c = httpx.Client(transport=httpx.MockTransport(repondre))
    r = vl.verifier_url(c, 'https://a.org/p')
    assert appels == ['HEAD', 'GET'] and r['etat'] == 'ok'


def test_une_redirection_est_signalee_avec_sa_destination():
    c = client({'https://a.org/vieux': (301, 'https://a.org/neuf'), 'https://a.org/neuf': 200})
    r = vl.verifier_url(c, 'https://a.org/vieux')
    assert r['etat'] == 'ok' and r['finale'] == 'https://a.org/neuf'


def test_rapport_sans_pdf_ne_verifie_que_la_source():
    appels = []
    c = client({'https://a.org/p': 200}, appels)
    [res] = vl.verifier_catalogue([rapport('a', 'https://a.org/p')], c, pause=0)
    assert [u for _, u in appels] == ['https://a.org/p'] and res['ok']


def test_la_date_ne_change_que_si_tous_les_liens_sont_bons():
    rapports = [rapport('bon', 'https://a.org/1', 'https://a.org/1.pdf'), rapport('pdf-mort', 'https://a.org/2', 'https://a.org/2.pdf')]
    c = client({'https://a.org/1': 200, 'https://a.org/1.pdf': 200, 'https://a.org/2': 200, 'https://a.org/2.pdf': 404})
    resultats = vl.verifier_catalogue(rapports, c, pause=0)
    assert vl.mettre_a_jour(rapports, resultats, '2027-01-15') == ['bon']
    assert [r['checked_on'] for r in rapports] == ['2027-01-15', '2026-12-01']


def test_ecriture_du_catalogue_garde_le_format(tmp_path):
    chemin = tmp_path / 'catalogue.json'
    donnees = [{'id': 'a', 'title': 'Évaluation à mi-parcours – Côte d’Ivoire'}]
    vl.ecrire_catalogue(chemin, donnees)
    texte = chemin.read_text(encoding='utf-8')
    assert texte == json.dumps(donnees, ensure_ascii=False, indent=2) + '\n' and 'Côte d’Ivoire' in texte


def test_empreinte_du_pdf():
    contenu = b'%PDF-1.7 rapport'
    c = client({'https://a.org/r.pdf': contenu})
    assert vl.empreinte(c, 'https://a.org/r.pdf') == hashlib.sha256(contenu).hexdigest()


def test_code_de_sortie():
    assert vl.code_sortie([{'liens': [{'etat': 'ok'}, {'etat': 'a_verifier'}]}]) == 0
    assert vl.code_sortie([{'liens': [{'etat': 'casse'}]}]) == 1
