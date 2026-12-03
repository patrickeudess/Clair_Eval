import json
import re
import sqlite3
import pytest
from fastapi.testclient import TestClient
from app.main import ROOT, create_app, check, numbers

@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv('OPEN_PROTOTYPE', 'false')
    monkeypatch.setenv('REVIEW_TOKEN', 'test-only-token')
    monkeypatch.delenv('LLM_API_KEY', raising=False)
    return TestClient(create_app(tmp_path/'test.sqlite'))

AUTH={'Authorization':'Bearer test-only-token'}
def atelier(c): return c.get('/api/atelier',headers=AUTH).json()
def review(**updates):
    return dict(pseudonyme='Testeur A',chiffres=2,constats=2,recommandations=2,erreurs_graves=[],justification_nombres='Les écarts correspondent à la numérotation des paragraphes sources.',confirmation_sources=True,decision='publier')|updates

def test_no_draft_leak(client):
    assert client.get('/api/publication').json()=={'published':False}
    assert client.get('/api/atelier').status_code==401
    assert client.get('/api/export').status_code==401
    assert client.post('/api/versions/1/relire',json=review()).status_code==401

def test_numeric_control():
    assert numbers('54,0 % et 25 jours')==numbers('54.00 % et 25 jours')
    c=check({'passages':[{'text':'25 jours en 2024'}]}, {'texte':'26 jours en 2024'})
    assert '25' in c['manquants'] and '26' in c['nouveaux']

@pytest.mark.parametrize('updates',[{'erreurs_graves':['constat inversé']},{'chiffres':1},{'confirmation_sources':False}])
def test_block_publication(client,updates):
    assert client.post('/api/versions/1/relire',headers=AUTH,json=review(**updates)).status_code==422
    assert not client.get('/api/publication').json()['published']

def test_publish_correct_and_revalidate(client):
    assert client.post('/api/versions/1/relire',headers=AUTH,json=review()).status_code==200
    original=client.get('/api/publication').json()
    assert original['published'] and original['mention']=='relue par une personne'
    content=atelier(client)['versions'][0]['content']
    content['resultat']='Une correction humaine qui nécessite une nouvelle validation.'
    assert client.post('/api/versions/1/corriger',headers=AUTH,json={'content':content,'correction':'Reformulation du résultat.'}).json()['version']==2
    assert client.get('/api/publication').json()==original
    assert client.post('/api/versions/1/relire',headers=AUTH,json=review()).status_code==409
    assert client.post('/api/versions/2/relire',headers=AUTH,json=review()).status_code==200
    d=atelier(client)
    assert len(d['versions'])==2 and len(d['reviews'])==2
    assert d['versions'][0]['raw']==d['versions'][1]['raw']
    assert 'pseudonyme' not in json.dumps(client.get('/api/publication').json())

def test_refusal_exports_provider(client):
    assert client.post('/api/versions/1/relire',headers=AUTH,json=review(decision='refuser',erreurs_graves=['chiffre modifié'])).status_code==200
    assert not client.get('/api/publication').json()['published']
    assert len(client.get('/api/export',headers=AUTH).json()['reviews'])==1
    assert 'relectures' in client.get('/api/export?format=csv',headers=AUTH).text
    assert client.post('/api/generer',headers=AUTH).status_code==503
    assert client.get('/api/export?format=exe',headers=AUTH).status_code==422

def test_pages_security(client):
    for route in ['/','/relecture','/f/cantines']:
        r=client.get(route)
        assert r.status_code==200 and 'Content-Security-Policy' in r.headers
        assert 'set-cookie' not in r.headers


def test_unexplained_numeric_change_blocks(client):
    content=atelier(client)['versions'][0]['content']
    content['chiffres']=content['chiffres'].replace('25', '26')
    assert client.post('/api/versions/1/corriger',headers=AUTH,json={'content':content,'correction':'Chiffre changé pour tester le contrôle.'}).status_code==200
    assert client.post('/api/versions/2/relire',headers=AUTH,json=review(justification_nombres='')).status_code==422
    assert not client.get('/api/publication').json()['published']


def test_open_prototype_keeps_review_gate(tmp_path, monkeypatch):
    monkeypatch.setenv('OPEN_PROTOTYPE','true')
    c=TestClient(create_app(tmp_path/'open.sqlite'))
    assert c.get('/api/config').json()['open_prototype']
    assert c.get('/api/atelier').status_code==200
    assert c.get('/api/export').status_code==200
    assert c.post('/api/versions/1/relire',json=review(chiffres=0)).status_code==422
    assert not c.get('/api/publication').json()['published']


def test_accents_preserved(client):
    version=atelier(client)['versions'][0]
    assert version['source']['title']=='Cantines scolaires en Côte d’Ivoire : évaluation à mi-parcours'
    assert 'Tu rédiges une proposition NON VALIDÉE' in version['prompt']


def test_every_question_offers_all_marks():
    script=(ROOT/'app/static/review.js').read_text(encoding='utf-8')
    notes=script[script.index('const NOTES'):script.index('const ERREURS')]
    assert re.findall(r'\[(\d),',notes)==['2','1','0']
    for error in ['chiffre modifié','constat inversé','recommandation inventée','autre erreur grave']:
        assert error in script


def test_publication_shows_its_source_passages(client):
    client.post('/api/versions/1/relire',headers=AUTH,json=review())
    source=client.get('/api/publication').json()['source']
    ids={p['id'] for p in source['passages']}
    assert set(source['passages_par_champ'])=={'resultat','chiffres','limites','recommandations'}
    assert all(wanted and set(wanted)<=ids for wanted in source['passages_par_champ'].values())
    assert 'facts' not in source and 'brouillon' not in source


@pytest.mark.parametrize('value',[None,'','false','oui','1'])
def test_closed_by_default(tmp_path, monkeypatch, value):
    if value is None: monkeypatch.delenv('OPEN_PROTOTYPE',raising=False)
    else: monkeypatch.setenv('OPEN_PROTOTYPE',value)
    monkeypatch.delenv('REVIEW_TOKEN',raising=False)
    c=TestClient(create_app(tmp_path/'closed.sqlite'))
    assert not c.get('/api/config').json()['open_prototype']
    content={k:'Texte de remplacement non autorisé.' for k in ('resultat','chiffres','limites','recommandations')}
    def statuses(headers):
        return {c.get('/api/atelier',headers=headers).status_code,
                c.get('/api/export',headers=headers).status_code,
                c.post('/api/generer',headers=headers).status_code,
                c.post('/api/versions/1/corriger',headers=headers,json={'content':content,'correction':'Modification refusée.'}).status_code,
                c.post('/api/versions/1/relire',headers=headers,json=review()).status_code}
    assert statuses({})=={503}
    assert statuses({'Authorization':'Bearer '})=={503}
    monkeypatch.setenv('REVIEW_TOKEN','test-only-token')
    assert statuses({})=={401}
    assert c.get('/api/atelier',headers=AUTH).status_code==200
    assert c.get('/').status_code==200 and not c.get('/api/publication').json()['published']


def current_source():
    return json.loads((ROOT/'corpus/pam-2025.json').read_text(encoding='utf-8'))


def test_initial_draft_has_no_anomaly_and_every_number_is_placed():
    source=current_source()
    c=check(source,source['brouillon'])
    assert not (c['manquants'] or c['nouveaux'] or c['deplaces'])
    placed={str(f['valeur']) for f in source['facts'] if 'champs' in f}
    assert {n for p in source['passages'] for n in numbers(p['text'])}==placed


def test_moved_number_needs_justification(client):
    content=atelier(client)['versions'][0]['content']
    content['resultat']+=' Les écoles ont reçu vingt-cinq jours de repas.'
    assert client.post('/api/versions/1/corriger',headers=AUTH,json={'content':content,'correction':'Chiffre déplacé pour tester.'}).status_code==200
    c=atelier(client)['versions'][0]['checks']
    assert c['deplaces']==[{'nombre':'25','champ':'resultat','attendus':['chiffres']}]
    assert not (c['manquants'] or c['nouveaux'])
    assert client.post('/api/versions/2/relire',headers=AUTH,json=review(justification_nombres='')).status_code==422
    assert client.post('/api/versions/2/relire',headers=AUTH,json=review()).status_code==200


def test_changed_rank_is_not_masked():
    source=current_source()
    content=source['brouillon']|{'chiffres':source['brouillon']['chiffres'].replace('deuxième','première')}
    c=check(source,content)
    assert c['manquants']==['2e'] and c['nouveaux']==['1e']


def test_old_version_is_rechecked_without_rewriting(tmp_path, monkeypatch):
    monkeypatch.setenv('OPEN_PROTOTYPE','true')
    path=tmp_path/'old.sqlite'
    create_app(path)
    old_checks={'manquants':[],'nouveaux':[],'avertissement':'ancien'}
    con=sqlite3.connect(path)
    row=con.execute('SELECT content,source FROM versions').fetchone()
    content=json.loads(row[0]); source=json.loads(row[1])
    content['resultat']+=' Soit 25 jours de repas.'
    for f in source['facts']: f.pop('champs',None)
    con.execute('UPDATE versions SET content=?,source=?,checks=?',(json.dumps(content),json.dumps(source),json.dumps(old_checks)))
    con.commit(); con.close()
    c=TestClient(create_app(path))
    checks=c.get('/api/atelier').json()['versions'][0]['checks']
    assert checks['deplaces'] and checks['controle_initial']==old_checks
    assert c.post('/api/versions/1/relire',json=review(justification_nombres='')).status_code==422
    con=sqlite3.connect(path)
    assert json.loads(con.execute('SELECT checks FROM versions').fetchone()[0])==old_checks
    con.close()

def retrait(**updates):
    return dict(pseudonyme='Testeur A', motif='Un chiffre du résultat ne correspond pas au rapport.')|updates

def test_withdraw_hides_the_fiche_and_keeps_the_journal(client):
    assert client.post('/api/retirer',json=retrait()).status_code==401
    assert client.post('/api/retirer',headers=AUTH,json=retrait()).status_code==409
    assert client.post('/api/versions/1/relire',headers=AUTH,json=review()).status_code==200
    assert client.post('/api/retirer',headers=AUTH,json=retrait(motif='trop court')).status_code==422
    assert client.post('/api/retirer',headers=AUTH,json=retrait()).json()=={'retiree':1}
    public=client.get('/api/publication').json()
    assert public['published'] is False and public['retiree']['rapport'].startswith('https://')
    assert 'motif' not in json.dumps(public) and 'Testeur' not in json.dumps(public)
    cantines=next(r for r in client.get('/api/catalogue').json()['reports'] if r['summary_key'])
    assert cantines['summary_status']=='pending'
    d=atelier(client)
    assert d['published_version'] is None and len(d['versions'])==1 and len(d['reviews'])==1
    assert d['retraits'][0]['payload']['motif'].startswith('Un chiffre')
    assert 'retraits' in client.get('/api/export?format=csv',headers=AUTH).text
    assert client.post('/api/retirer',headers=AUTH,json=retrait()).status_code==409

def test_withdrawn_fiche_can_be_published_again_after_review(client):
    client.post('/api/versions/1/relire',headers=AUTH,json=review())
    client.post('/api/retirer',headers=AUTH,json=retrait())
    assert client.post('/api/versions/1/relire',headers=AUTH,json=review(chiffres=1)).status_code==422
    assert not client.get('/api/publication').json()['published']
    assert client.post('/api/versions/1/relire',headers=AUTH,json=review()).status_code==200
    assert client.get('/api/publication').json()['published']
