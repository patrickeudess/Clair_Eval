from urllib.parse import urlparse
from fastapi.testclient import TestClient
from app.main import create_app


def test_catalogue_provenance_and_routes(tmp_path):
    c=TestClient(create_app(tmp_path/'catalogue.sqlite'))
    reports=c.get('/api/catalogue').json()['reports']
    assert len(reports)==10
    assert len({r['id'] for r in reports})==10
    for r in reports:
        assert urlparse(r['source_url']).hostname in {'www.wfp.org','www.unicef.org','cotedivoire.un.org'}
        assert r['year_note'] and r['period'] and r['checked_on']
        assert c.get('/rapports/'+r['id']).status_code==200
        assert c.get('/api/rapports/'+r['id']).json()==r
    assert c.get('/api/rapports/absent').status_code==404
    assert c.get('/rapports/absent').status_code==404
    assert all(r['summary_status']!='available' for r in reports)
    en_attente=[r['summary_key'] for r in reports if r['summary_status']=='pending']
    assert len(en_attente)==5
    assert 'catalogue.js' in c.get('/').text
    for cle in en_attente:
        assert 'public.js' in c.get('/f/'+cle).text
    assert c.get('/f/inconnue').status_code==404


def test_status_follows_real_publication(tmp_path,monkeypatch):
    monkeypatch.setenv('OPEN_PROTOTYPE','true')
    c=TestClient(create_app(tmp_path/'catalogue.sqlite'))
    review={'pseudonyme':'Test','chiffres':2,'constats':2,'recommandations':2,'confirmation_sources':True,'decision':'publier'}
    assert c.post('/api/versions/1/relire',json=review).status_code==200
    reports=c.get('/api/catalogue').json()['reports']
    assert [r['id'] for r in reports if r['summary_status']=='available']==['cantines-2025']
    assert 'content' not in c.get('/api/rapports/cantines-2025').json()


def test_catalogue_keeps_accents(tmp_path):
    # Sous Windows, une lecture sans encodage explicite transforme « é » en « Ã© ».
    c=TestClient(create_app(tmp_path/'accents.sqlite'))
    reports=c.get('/api/catalogue').json()['reports']
    texts=[r['title'] for r in reports]+[r['year_note'] for r in reports]
    assert not any('Ã' in t or 'â€' in t for t in texts)
    assert 'évaluation' in c.get('/api/rapports/cantines-2025').json()['title']
