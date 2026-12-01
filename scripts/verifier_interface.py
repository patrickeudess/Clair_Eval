"""Vérification navigateur sur une base temporaire, jamais sur les données utilisateur.
Requiert playwright et un Chromium installé. Exécuter avec le Python qui fournit playwright.
"""
import os
from pathlib import Path
import subprocess
import tempfile
import time
import urllib.request
from playwright.sync_api import sync_playwright

ROOT=Path(__file__).resolve().parent.parent
with tempfile.TemporaryDirectory() as tmp:
    env=os.environ|{'DATABASE_PATH':tmp+'/qa.sqlite','REVIEW_TOKEN':'qa-ephemeral-token','OPEN_PROTOTYPE':'false'}
    process=subprocess.Popen([str(ROOT/'.venv/bin/python'),'-m','uvicorn','app.main:app','--port','3001','--no-access-log'],cwd=ROOT,env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
    try:
        for _ in range(50):
            try:
                urllib.request.urlopen('http://127.0.0.1:3001/health');break
            except OSError: time.sleep(.1)
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
            page=browser.new_page(viewport={'width':1365,'height':900})
            errors=[]
            page.on('pageerror',lambda error:errors.append(str(error)))
            page.goto('http://127.0.0.1:3001/f/cantines')
            page.get_by_text('La première fiche est en préparation').wait_for()
            page.goto('http://127.0.0.1:3001/relecture')
            page.locator('#token').fill('qa-ephemeral-token')
            page.get_by_role('button',name='Ouvrir l’atelier').click()
            page.locator('#atelier').wait_for(state='visible')
            page.locator('#pseudo').fill('Test automatisé')
            for field in ['chiffres','constats','recommandations']:
                page.locator('#score-'+field).select_option('2')
            page.locator('#confirmed').check()
            page.locator('[value="constat inversé"]').check()
            page.get_by_role('button',name='Valider et publier cette version').click()
            page.get_by_text('Publication bloquée :',exact=False).wait_for()
            page.locator('[value="constat inversé"]').uncheck()
            page.get_by_role('button',name='Valider et publier cette version').click()
            page.get_by_text('Fiche publiée.',exact=False).wait_for()
            page.goto('http://127.0.0.1:3001/f/cantines')
            page.get_by_text('relue par une personne',exact=True).wait_for()
            assert page.get_by_text('25 jours',exact=False).count()>0
            page.set_viewport_size({'width':390,'height':844})
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.goto('http://127.0.0.1:3001/relecture')
            page.locator('#token').fill('qa-ephemeral-token')
            page.get_by_role('button',name='Ouvrir l’atelier').click()
            page.locator('#atelier').wait_for(state='visible')
            assert page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            page.locator('#resultat').fill('Une correction de test à relire avant toute publication.')
            page.locator('#correction').fill('Vérifier la conservation de la version publiée.')
            page.get_by_role('button',name='Enregistrer une nouvelle version').click()
            page.get_by_text('Nouvelle version enregistrée.',exact=False).wait_for()
            assert 'Version 2' in page.locator('#version').inner_text()
            page.goto('http://127.0.0.1:3001/f/cantines')
            page.get_by_text('relue par une personne',exact=True).wait_for()
            assert 'Une correction de test' not in page.locator('#publication').inner_text()
            assert not errors, errors
            browser.close()
        print('Parcours navigateur validé : connexion, refus, publication, correction, conservation, mobile 390 px. Aucune erreur JavaScript.')
    finally:
        process.terminate();process.wait(timeout=10)
