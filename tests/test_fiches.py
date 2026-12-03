"""Plusieurs fiches : chacune a son brouillon, sa publication, ses retraits et ses droits de reproduction."""
import json
import sqlite3

import pytest
from fastapi.testclient import TestClient

from app.main import FIELDS, charger_fiches, check, create_app, has_anomaly, parties_manquantes

AUTH = {'Authorization': 'Bearer test-only-token'}
FICHES = charger_fiches()


def review(**updates):
    return dict(pseudonyme='Testeur A', chiffres=2, constats=2, recommandations=2, erreurs_graves=[],
                justification_nombres='', confirmation_sources=True, decision='publier') | updates


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('OPEN_PROTOTYPE', 'false')
    monkeypatch.setenv('REVIEW_TOKEN', 'test-only-token')
    monkeypatch.delenv('LLM_API_KEY', raising=False)
    return TestClient(create_app(tmp_path / 'fiches.sqlite'))


def version_de(c, cle):
    return c.get('/api/atelier?fiche=' + cle, headers=AUTH).json()['versions'][0]


@pytest.mark.parametrize('cle', sorted(FICHES))
def test_each_draft_is_complete_sourced_and_without_numeric_anomaly(cle):
    source = FICHES[cle]['source']
    assert not parties_manquantes(source['brouillon'])
    assert not has_anomaly(check(source, source['brouillon']))
    ids = {p['id'] for p in source['passages']}
    assert set(source['passages_par_champ']) == set(FIELDS)
    assert all(i in ids for v in source['passages_par_champ'].values() for i in v)
    assert all(p['text'].strip() and p['page_pdf'] for p in source['passages'])


@pytest.mark.parametrize('cle', sorted(set(FICHES) - {'cantines'}))
def test_ai_drafts_say_so_and_keep_their_traceability(client, cle):
    v = version_de(client, cle)
    assert v['model'].startswith('Claude') and v['prompt'].startswith('Version 2')
    brut = json.loads(v['raw'])
    assert brut['statut'] == 'Brouillon généré par IA — à vérifier'
    assert brut['tracabilite'] and isinstance(brut['ambiguites'], list)
    assert v['content'] == FICHES[cle]['source']['brouillon']


def test_nothing_is_public_before_a_human_review(client):
    for cle in FICHES:
        assert client.get('/api/publication?fiche=' + cle).json() == {'published': False}
    assert client.get('/api/publication?fiche=inconnue').status_code == 404
    assert client.get('/api/fiches').status_code == 401


def test_publishing_one_fiche_leaves_the_others_unpublished(client):
    v = version_de(client, 'strategie-pam')
    assert client.post(f"/api/versions/{v['id']}/relire", headers=AUTH, json=review()).status_code == 200
    public = client.get('/api/publication?fiche=strategie-pam').json()
    assert public['published'] and public['content'] == v['content']
    assert public['source']['emetteur'] == 'PAM' and 'indépendante' in public['source']['nature']
    assert not client.get('/api/publication').json()['published']  # cantines, par défaut
    statuts = {r['summary_key']: r['summary_status'] for r in client.get('/api/catalogue').json()['reports'] if r['summary_key']}
    assert statuts['strategie-pam'] == 'available' and statuts['cantines'] == 'pending'
    liste = {f['cle']: f for f in client.get('/api/fiches', headers=AUTH).json()['fiches']}
    assert liste['strategie-pam']['publiee'] == v['id'] and liste['cantines']['publiee'] is None


def test_versions_stay_inside_their_fiche(client):
    pam, eau = version_de(client, 'strategie-pam'), version_de(client, 'eau-assainissement')
    # Corriger la fiche PAM ne rend pas la version de l'eau « ancienne ».
    content = pam['content'] | {'resultat': pam['content']['resultat'] + ' Correction de test.'}
    nouvelle = client.post(f"/api/versions/{pam['id']}/corriger", headers=AUTH,
                           json={'content': content, 'correction': 'Ajout pour tester.'}).json()['version']
    assert version_de(client, 'strategie-pam')['id'] == nouvelle
    assert version_de(client, 'eau-assainissement')['id'] == eau['id']
    assert client.post(f"/api/versions/{pam['id']}/relire", headers=AUTH, json=review()).status_code == 409
    d = client.get('/api/atelier?fiche=strategie-pam', headers=AUTH).json()
    assert {x['fiche'] for x in d['versions']} == {'strategie-pam'} and len(d['versions']) == 2


@pytest.mark.parametrize('cle', ['eau-assainissement', 'sante-enfants-femmes'])
def test_publication_blocked_until_reuse_permission(client, cle):
    assert FICHES[cle]['rapport']['reutilisation']['statut'] == 'permission_requise'
    v = version_de(client, cle)
    r = client.post(f"/api/versions/{v['id']}/relire", headers=AUTH, json=review())
    assert r.status_code == 422 and 'autorisation' in r.json()['detail']
    assert not client.get('/api/publication?fiche=' + cle).json()['published']
    # Refuser reste possible : la relecture est gardée au journal.
    assert client.post(f"/api/versions/{v['id']}/relire", headers=AUTH, json=review(decision='refuser')).status_code == 200


def test_withdrawal_only_touches_its_fiche(client):
    for cle in ('cantines', 'nations-unies-2024'):
        v = version_de(client, cle)
        assert client.post(f"/api/versions/{v['id']}/relire", headers=AUTH, json=review()).status_code == 200
    retrait = {'pseudonyme': 'Testeur A', 'motif': 'Le montant cité ne correspond pas au graphique.', 'fiche': 'nations-unies-2024'}
    assert client.post('/api/retirer', headers=AUTH, json=retrait).status_code == 200
    assert client.get('/api/publication?fiche=nations-unies-2024').json()['published'] is False
    assert client.get('/api/publication?fiche=cantines').json()['published'] is True
    d = client.get('/api/atelier?fiche=nations-unies-2024', headers=AUTH).json()
    assert d['retraits'][0]['fiche'] == 'nations-unies-2024' and 'fiche' not in d['retraits'][0]['payload']
    assert client.get('/api/atelier?fiche=cantines', headers=AUTH).json()['retraits'] == []
    assert client.post('/api/retirer', headers=AUTH, json=retrait | {'fiche': 'inconnue'}).status_code == 404


def test_generation_sends_the_chosen_report_only(client, monkeypatch):
    import httpx
    monkeypatch.setenv('LLM_API_KEY', 'test-only-key')
    monkeypatch.setenv('LLM_MODEL', 'modele-de-test')
    envois = []

    def repondre(request):
        envois.append(json.loads(request.content))
        return httpx.Response(200, json={'choices': [{'message': {'content': 'pas du json'}}]})
    vrai = httpx.AsyncClient
    monkeypatch.setattr(httpx, 'AsyncClient', lambda **kw: vrai(transport=httpx.MockTransport(repondre), **kw))
    assert client.post('/api/generer?fiche=nations-unies-2024', headers=AUTH).status_code == 502
    demande = json.loads(envois[0]['messages'][1]['content'])
    assert demande['document']['emetteur'] == 'Nations Unies' and 'pas une évaluation' in demande['document']['nature']
    assert {p['id'] for p in demande['passages']} == {p['id'] for p in FICHES['nations-unies-2024']['source']['passages']}


def test_single_fiche_database_is_migrated(tmp_path, monkeypatch):
    """Une base créée avant les fiches multiples garde sa publication « cantines »."""
    monkeypatch.setenv('OPEN_PROTOTYPE', 'true')
    path = tmp_path / 'ancienne.sqlite'
    con = sqlite3.connect(path)
    con.executescript('''CREATE TABLE versions (id INTEGER PRIMARY KEY, created_at TEXT NOT NULL, model TEXT NOT NULL,
        prompt TEXT NOT NULL, raw TEXT NOT NULL, content TEXT NOT NULL, correction TEXT NOT NULL, source TEXT NOT NULL, checks TEXT NOT NULL);
        CREATE TABLE reviews (id INTEGER PRIMARY KEY, version_id INTEGER NOT NULL, created_at TEXT NOT NULL, payload TEXT NOT NULL);
        CREATE TABLE publication (id INTEGER PRIMARY KEY CHECK(id=1), version_id INTEGER NOT NULL);
        CREATE TABLE retraits (id INTEGER PRIMARY KEY, version_id INTEGER NOT NULL, created_at TEXT NOT NULL, payload TEXT NOT NULL);''')
    source = FICHES['cantines']['source']
    for _ in range(2):
        con.execute('INSERT INTO versions VALUES(NULL,?,?,?,?,?,?,?,?)', ('2026-12-01', 'ancien', 'aucun', '{}',
                    json.dumps(source['brouillon']), 'ancienne', json.dumps(source), json.dumps(check(source, source['brouillon']))))
    con.execute('INSERT INTO publication VALUES(1,2)')
    con.commit(); con.close()
    c = TestClient(create_app(path))
    public = c.get('/api/publication').json()
    assert public['published'] and public['version'] == 2
    assert len(c.get('/api/atelier?fiche=cantines').json()['versions']) == 2
    for cle in set(FICHES) - {'cantines'}:
        assert len(c.get('/api/atelier?fiche=' + cle).json()['versions']) == 1
    con = sqlite3.connect(path)
    assert not con.execute("SELECT name FROM sqlite_master WHERE name='publication'").fetchone()
    con.close()
    TestClient(create_app(path))  # un second démarrage ne refait rien
    assert c.get('/api/publication').json()['version'] == 2


def test_atelier_offers_the_corpus_draft_to_complete_an_old_version(client):
    # L'atelier propose le texte, mais rien ne change tant que le relecteur ne l'enregistre pas.
    d = client.get('/api/atelier?fiche=cantines', headers=AUTH).json()
    assert d['brouillon_propose'] == FICHES['cantines']['source']['brouillon']
    assert len(d['versions']) == 1
