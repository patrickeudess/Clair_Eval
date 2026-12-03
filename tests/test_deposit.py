"""Contrats de dépôt, isolation des rapports et validation de la version exacte."""
import io
import json
import sqlite3
import pytest
from fastapi.testclient import TestClient
from pypdf import PdfWriter
from pypdf.generic import DictionaryObject, NameObject, DecodedStreamObject
from app.main import create_app, CHECKLIST, FIELDS, sentences


def pdf_bytes(text='The programme reached 80 households. Its effect remains uncertain.'):
    writer = PdfWriter()
    page = writer.add_blank_page(width=600, height=800)
    font = DictionaryObject({NameObject('/Type'): NameObject('/Font'), NameObject('/Subtype'): NameObject('/Type1'), NameObject('/BaseFont'): NameObject('/Helvetica')})
    page[NameObject('/Resources')] = DictionaryObject({NameObject('/Font'): DictionaryObject({NameObject('/F1'): writer._add_object(font)})})
    stream = DecodedStreamObject(); stream.set_data(f'BT /F1 12 Tf 40 700 Td ({text}) Tj ET'.encode())
    page[NameObject('/Contents')] = writer._add_object(stream)
    out = io.BytesIO(); writer.write(out); return out.getvalue()


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('OPEN_PROTOTYPE', 'true')
    monkeypatch.delenv('LLM_API_KEY', raising=False)
    return TestClient(create_app(tmp_path/'test.sqlite'))


def review(**updates):
    return {'pseudonyme':'Test', 'chiffres':2, 'constats':2, 'recommandations':2,
            'confirmation_sources':True, 'decision':'publier', 'checklist':{k:'verifie' for k in CHECKLIST},
            'justification_nombres':'Les nombres sont vérifiés dans leur contexte.'} | updates


def deposit(client):
    r = client.post('/api/importer', content=pdf_bytes()); assert r.status_code == 200, r.text
    upload = r.json(); assert upload['pages'][0]['page_pdf'] == 1
    body = {'upload_id':upload['upload_id'], 'pages':[1], 'title':'Rapport de test public',
            'organisation':'Organisme public', 'report_date':'2025-04-01', 'reference':'REF-2025',
            'project':'Programme eau', 'locality':'Abidjan', 'sector':'Eau', 'period':'2024 à 2025',
            'url':'https://example.org/rapport.pdf', 'public_document':True}
    r = client.post('/api/dossiers', json=body); assert r.status_code == 200, r.text
    assert client.post('/api/dossiers', json=body).status_code == 404  # import consommé
    return r.json()['report_id']


def test_deposit_publish_isolation_and_revalidation(client):
    first, second = deposit(client), deposit(client)
    assert len(client.get('/api/catalogue').json()['reports']) == 10
    assert client.get('/api/publication', params={'report_id':first}).json() == {'published':False}
    def version(rid): return client.get('/api/atelier', params={'report_id':rid}).json()['versions'][0]
    v = version(first)
    assert client.post(f"/api/versions/{v['id']}/relire", json=review()).status_code == 422
    content = {f:'Le programme a atteint 80 ménages. Son effet reste incertain.' for f in FIELDS}
    citations = {f:[['page-1'], ['page-1']] for f in FIELDS}
    r = client.post(f"/api/versions/{v['id']}/corriger", json={'content':content,'citations':citations,'correction':'Rédaction vérifiée sur les passages.'})
    assert r.status_code == 200, r.text
    vid = r.json()['version']
    assert client.post(f'/api/versions/{vid}/relire', json=review(checklist={})).status_code == 422
    assert client.post(f'/api/versions/{vid}/relire', json=review(checklist={k:'sans_objet' for k in CHECKLIST})).status_code == 422
    assert client.post(f'/api/versions/{vid}/relire', json=review()).status_code == 200
    published = client.get('/api/publication', params={'report_id':first}).json()
    assert published['reviewed_at'] and published['citations'] == citations
    assert 'Test' not in json.dumps(published)
    assert not client.get('/api/publication', params={'report_id':second}).json()['published']
    catalogue = client.get('/api/catalogue').json()['reports']
    assert len(catalogue) == 11 and catalogue[-1]['summary_key'] == first
    assert catalogue[-1]['project'] == 'Programme eau'
    content['resultat'] = 'Le programme a atteint 80 ménages selon le rapport.'
    r = client.post(f'/api/versions/{vid}/corriger', json={'content':content,'correction':'Modification après publication.'})
    assert r.status_code == 200
    new_id = r.json()['version']
    assert client.post(f'/api/versions/{vid}/relire', json=review()).status_code == 409
    assert client.post(f'/api/versions/{new_id}/relire', json=review()).status_code == 422
    assert client.get('/api/publication', params={'report_id':first}).json() == published
    assert len(client.get('/api/export', params={'report_id':second}).json()['versions']) == 1


def test_invalid_upload_and_private_access(client, monkeypatch):
    assert client.post('/api/importer', content=b'not a PDF').status_code == 422
    assert client.post('/api/importer', content=pdf_bytes('')).status_code == 422
    assert client.post('/api/importer', content=b'%PDF-'+b'x'*(8*1024*1024)).status_code == 413
    monkeypatch.setenv('OPEN_PROTOTYPE', 'false')
    monkeypatch.setenv('REVIEW_TOKEN', 'private')
    for url in ['/api/dossiers', '/api/atelier', '/api/export']:
        assert client.get(url).status_code == 401
    assert client.post('/api/importer', content=pdf_bytes()).status_code == 401


def test_forged_citations_rejected(client):
    v = client.get('/api/atelier').json()['versions'][0]
    refs = {f:[['invented-page'] for _ in sentences(t)] for f,t in v['content'].items()}
    assert client.post('/api/versions/1/corriger', json={'content':v['content'], 'citations':refs, 'correction':'Fausse référence.'}).status_code == 422
    assert client.post('/api/generer').status_code == 503


def test_generation_validates_sources_and_keeps_draft_private(client, monkeypatch):
    import app.main as main
    rid = deposit(client)
    monkeypatch.setenv('LLM_API_KEY','test-only'); monkeypatch.setenv('LLM_MODEL','test-model')
    content = {f:'Le programme a atteint 80 ménages.' for f in FIELDS}
    output = {'content':content, 'citations':{f:[['page-1']] for f in FIELDS}}
    class Response:
        def raise_for_status(self): pass
        def json(self): return {'choices':[{'message':{'content':json.dumps(output)}}]}
    class Provider:
        def __init__(self, **kwargs): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, **kwargs):
            assert kwargs['json']['store'] is False
            assert 'pseudonyme' not in kwargs['json']['messages'][1]['content']
            return Response()
    monkeypatch.setattr(main.httpx, 'AsyncClient', Provider)
    r = client.post('/api/generer', params={'report_id':rid}); assert r.status_code == 200, r.text
    assert not client.get('/api/publication', params={'report_id':rid}).json()['published']
    output['citations']['resultat'] = [['invented']]
    assert client.post('/api/generer', params={'report_id':rid}).status_code == 502
    output['citations'] = {'wrong':'shape'}
    assert client.post('/api/generer', params={'report_id':rid}).status_code == 502
    assert len(client.get('/api/atelier', params={'report_id':rid}).json()['versions']) == 2
