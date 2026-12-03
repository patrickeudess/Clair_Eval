"""Vérification navigateur sur une base temporaire, jamais sur les données utilisateur.
Requiert playwright et un navigateur Chromium, Chrome ou Edge (Linux, macOS, Windows).
Exécuter avec le Python qui fournit playwright ; CHROMIUM_PATH impose un navigateur précis.
"""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request
from playwright.sync_api import Error, sync_playwright

ROOT=Path(__file__).resolve().parent.parent

def server_python():
    """Python du projet (.venv, Windows ou Unix), sinon celui qui exécute ce script."""
    for relative in ('.venv/Scripts/python.exe','.venv/bin/python'):
        if (ROOT/relative).exists(): return str(ROOT/relative)
    return sys.executable

def launch_browser(p):
    """CHROMIUM_PATH, sinon Chromium système, sinon celui de Playwright, Chrome ou Edge."""
    args=['--no-sandbox'] if sys.platform.startswith('linux') else []
    path=os.getenv('CHROMIUM_PATH')
    if not path and Path('/usr/bin/chromium').exists(): path='/usr/bin/chromium'
    if path: return p.chromium.launch(executable_path=path,headless=True,args=args)
    errors=[]
    for channel in (None,'chrome','msedge'):
        try: return p.chromium.launch(channel=channel,headless=True,args=args)
        except Error as exc: errors.append(f'{channel or "chromium"} : {exc.message}')
    sys.exit('Aucun navigateur utilisable.\n'+'\n'.join(errors))

with tempfile.TemporaryDirectory() as tmp:
    env=os.environ|{'DATABASE_PATH':tmp+'/qa.sqlite','REVIEW_TOKEN':'qa-ephemeral-token','OPEN_PROTOTYPE':'false'}
    process=subprocess.Popen([server_python(),'-m','uvicorn','app.main:app','--port','3001','--no-access-log'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen('http://127.0.0.1:3001/health');break
            except OSError: time.sleep(.1)
        with sync_playwright() as p:
            browser=launch_browser(p)
            page=browser.new_page(viewport={'width':1365,'height':900})
            errors=[]
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto('http://127.0.0.1:3001/f/cantines')
            page.get_by_role('heading',name='Cette fiche n’est pas encore publiée').wait_for()
            button=lambda name:page.get_by_role('button',name=name,exact=True)
            fits=lambda:page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            def login(adresse='/relecture?fiche=cantines'):
                page.goto('http://127.0.0.1:3001'+adresse)
                page.locator('#token').fill('qa-ephemeral-token')
                button('Entrer').click()
                page.locator('#atelier').wait_for(state='visible')
            def answer(*names):
                for name in names:
                    page.get_by_label(name,exact=True).check()
                    button('Suivant').click()
            def message(text): page.locator('#message').get_by_text(text,exact=False).wait_for()
            # Sans fiche choisie : la liste des brouillons, avec les droits de reproduction.
            login('/relecture')
            page.get_by_role('heading',name='Choisissez une fiche à vérifier').wait_for()
            assert page.locator('.liste-fiches li').count()==5
            assert page.locator('.liste-fiches .droits',has_text='Publication bloquée').count()==2
            login()
            assert page.locator('footer a').inner_text()=='Page d’accueil'
            def visible(selector):
                # Éléments à l'écran, et jamais recouverts même en partie par le message.
                return page.locator(selector).evaluate_all('''items=>{const m=document.querySelector('#message').getBoundingClientRect();
                    return items.every(e=>{const r=e.getBoundingClientRect();return r.top>=0&&r.top<innerHeight&&(r.top>=m.bottom||r.bottom<=m.top)})}''')
            page.set_viewport_size({'width':442,'height':557})
            button('Commencer').click()
            button('Suivant').click()
            message('Choisissez une réponse')
            assert visible('.reponses label')
            page.set_viewport_size({'width':1365,'height':900})
            answer('Oui, c’est pareil','Oui, c’est pareil')
            page.get_by_label('Non, c’est faux',exact=True).check()
            page.get_by_label('Le sens est inversé',exact=True).check()
            button('Suivant').click()
            answer('Oui, c’est pareil','Oui, c’est pareil','Oui, c’est pareil')
            page.get_by_role('heading',name='La fiche n’est pas prête').wait_for()
            # La raison est écrite à côté des boutons, avec le moyen de corriger.
            page.locator('.raisons').get_by_text('vous avez répondu',exact=False).wait_for()
            assert page.locator('.raisons').get_by_role('button',name='Corriger le texte').count()==1
            assert button('Publier la fiche').count()==0
            button('Revoir : Chiffres').click()
            page.get_by_label('Oui, c’est pareil',exact=True).check()
            for _ in range(4): button('Suivant').click()
            page.get_by_role('heading',name='Publier cette fiche ?').wait_for()
            button('Publier la fiche').click()
            message('Votre surnom ne peut contenir que')
            page.locator('#pseudo').fill('Test automatisé')
            button('Publier la fiche').click()
            message('Cochez la case')
            page.set_viewport_size({'width':442,'height':557})
            button('Publier la fiche').click()
            assert visible('.confirme')
            page.set_viewport_size({'width':1365,'height':900})
            page.locator('#confirmed').check()
            button('Publier la fiche').click()
            page.get_by_role('heading',name='C’est fait. La fiche est publiée.').wait_for()
            assert page.locator('#message').inner_text()==''
            assert page.locator('footer a').inner_text()=='Lire la fiche publiée'
            for width in (1365,390,320):
                page.set_viewport_size({'width':width,'height':844})
                page.goto('http://127.0.0.1:3001/f/cantines')
                page.get_by_text('Fiche relue par une personne.',exact=False).wait_for()
                for name in ('Chiffres','Attention','Conseils'):
                    button('Suivant').click()
                    assert button(name).get_attribute('aria-current')=='true'
                    assert fits(),width
                button('Chiffres').click()
                assert page.get_by_text('25 jours',exact=False).count()>0
                page.locator('.feuille').get_by_text('D’où vient cette information ?').click()
                assert page.locator('#publication blockquote').first.is_visible() and fits()
                page.get_by_text('De quel programme s’agit-il ?').click()
                page.get_by_text('McGovern-Dole',exact=False).first.wait_for()
                page.get_by_text('Qui est responsable ?').click()
                assert page.get_by_text('Contact non précisé',exact=False).is_visible() and fits(),width
            page.set_viewport_size({'width':390,'height':844})
            login()
            assert fits()
            button('Vérifier à nouveau').click()
            button('Corriger ce texte').click()
            button('Enregistrer').click()
            message('Le texte n’a pas changé')
            page.locator('#nouveau-texte').fill('Une correction de test : vingt-cinq jours à relire avant toute publication.')
            page.locator('#pourquoi').fill('Vérifier la conservation de la version publiée.')
            button('Enregistrer').click()
            message('Correction enregistrée.')
            assert fits()
            answer(*['Oui, c’est pareil']*6)
            page.get_by_text('Le nombre 25 est dans « Résultat ». On l’attend dans « Chiffres ».').wait_for()
            button('Suivant').click()
            page.locator('.raisons').get_by_text('Un chiffre signalé n’est pas expliqué.',exact=False).wait_for()
            assert button('Publier la fiche').count()==0
            page.locator('#pseudo').fill('Test automatisé')
            button('Refuser la fiche').click()
            page.get_by_role('heading',name='C’est noté. La fiche est refusée.').wait_for()
            page.goto('http://127.0.0.1:3001/f/cantines')
            page.get_by_text('Fiche relue par une personne.',exact=False).wait_for()
            assert 'Une correction de test' not in page.locator('#publication').inner_text()
            login()
            page.get_by_text('Une ancienne version de cette fiche est en ligne (version 1).').wait_for()
            button('Retirer la fiche publiée').click()
            page.get_by_role('heading',name='Retirer la fiche publiée ?').wait_for()
            page.locator('#pseudo').fill('Test automatisé')
            button('Retirer la fiche').click()
            message('Expliquez le problème')
            assert visible('#motif') and fits()
            page.locator('#motif').fill('Vérification du retrait par le parcours automatique.')
            button('Retirer la fiche').click()
            page.get_by_role('heading',name='C’est fait. La fiche est retirée.').wait_for()
            assert button('Retirer la fiche publiée').count()==0
            page.goto('http://127.0.0.1:3001/f/cantines')
            page.get_by_role('heading',name='Cette fiche est retirée').wait_for()
            assert page.get_by_role('link',name='Lire le rapport original').get_attribute('href').startswith('https://')
            assert 'Vérification du retrait' not in page.locator('#publication').inner_text() and fits()
            assert not errors, errors
            browser.close()
        print('Parcours navigateur validé : connexion, questions, blocages, publication, correction, refus, conservation, retrait, mobile 320 et 390 px. Aucune erreur JavaScript.')
    finally:
        process.terminate();process.wait(timeout=10)
