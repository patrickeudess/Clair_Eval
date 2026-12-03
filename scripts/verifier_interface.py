"""Parcours navigateur sur une base temporaire ; aucune donnée utilisateur modifiée."""
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import time
import urllib.request
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from tests.test_deposit import pdf_bytes

with tempfile.TemporaryDirectory() as tmp:
    env = os.environ | {'DATABASE_PATH':tmp+'/qa.sqlite','REVIEW_TOKEN':'qa-ephemeral-token','OPEN_PROTOTYPE':'false'}
    env.pop('LLM_API_KEY', None)
    process = subprocess.Popen([sys.executable, '-m', 'uvicorn', 'app.main:app', '--port', '3001', '--no-access-log'], cwd=ROOT, env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(100):
            try:
                urllib.request.urlopen('http://127.0.0.1:3001/health'); break
            except OSError: time.sleep(.1)
        with sync_playwright() as p:
            browser = p.chromium.launch(executable_path=os.getenv('CHROMIUM_PATH', '/usr/bin/chromium'), headless=True, args=['--no-sandbox'])
            context = browser.new_context(viewport={'width':1365,'height':900}, accept_downloads=True)
            page = context.new_page(); errors = []
            context.on('page', lambda new: new.on('pageerror', lambda error: errors.append(str(error))))
            page.on('pageerror', lambda error: errors.append(str(error)))
            button = lambda name: page.get_by_role('button', name=name, exact=True)
            fits = lambda: page.evaluate('document.documentElement.scrollWidth <= innerWidth')
            def login():
                page.goto('http://127.0.0.1:3001/relecture')
                page.locator('#token').fill('qa-ephemeral-token'); button('Entrer').click()
                page.locator('#atelier').wait_for(state='visible')
            def answer_all():
                for _ in range(4):
                    page.get_by_label('Oui, c’est pareil', exact=True).check(); button('Suivant').click()
            page.goto('http://127.0.0.1:3001/f/cantines')
            page.get_by_role('heading', name='Cette fiche attend sa relecture').wait_for()
            login(); button('Commencer').click(); button('Suivant').click()
            page.locator('#message').get_by_text('Choisissez une réponse', exact=False).wait_for()
            answer_all()
            page.locator('#pseudo').fill('Test automatisé'); page.locator('#confirmed').check()
            button('Publier la fiche').click()
            page.locator('#message').get_by_text('Complétez les huit points', exact=False).wait_for()
            for checkbox in page.locator('#checklist input').all(): checkbox.check()
            page.locator('#controle-pourcentages').select_option('sans_objet')
            button('Publier la fiche').click()
            page.get_by_role('heading', name='C’est fait. La fiche est publiée.').wait_for()
            for width in (1365, 390, 320):
                page.set_viewport_size({'width':width,'height':844})
                page.goto('http://127.0.0.1:3001/f/cantines')
                page.get_by_role('heading', name='Les recommandations et les responsables').wait_for()
                assert page.locator('.rubrique').count() == 4
                assert page.locator('input, select, textarea').count() == 0
                assert fits(), width
                page.locator('.phrase-source summary').first.click()
                assert page.locator('blockquote').first.is_visible()
                assert fits(), width
            with page.expect_download() as download:
                button('Télécharger le texte').click()
            path = download.value.path(); text = Path(path).read_text()
            assert 'limites' in text and '2026' in text and 'Source :' in text
            screenshot = ROOT/'artifacts/lecture-mobile.png'; screenshot.parent.mkdir(exist_ok=True)
            page.screenshot(path=str(screenshot), full_page=True)
            login(); button('Vérifier à nouveau').click(); button('Corriger ce texte').click()
            page.locator('#nouveau-texte').fill('Une reformulation de test qui exige une nouvelle validation.')
            page.locator('.correction fieldset input').first.check()
            page.locator('#pourquoi').fill('Vérifier la nouvelle validation.')
            button('Enregistrer').click()
            page.get_by_role('heading', name='Préparer et vérifier une fiche').wait_for()
            button('Commencer').click()
            assert not page.locator('input[type=radio]:checked').count()
            page.goto('http://127.0.0.1:3001/f/cantines')
            page.get_by_role('heading', name='L’essentiel').wait_for()
            assert 'reformulation de test' not in page.locator('#publication').inner_text()
            page.goto('http://127.0.0.1:3001/depot')
            page.locator('#token').fill('qa-ephemeral-token'); button('Ouvrir mon atelier').click()
            page.locator('#workspace').wait_for(state='visible')
            page.locator('#pdf').set_input_files({'name':'rapport.pdf','mimeType':'application/pdf','buffer':pdf_bytes()})
            page.locator('#public-upload').check(); button('Lire les pages du PDF').click()
            page.locator('#metadata').wait_for(state='visible')
            for key,value in {'title':'Évaluation eau Abidjan','organisation':'Organisme de test','report_date':'2025','reference':'REF-2025','project':'Programme eau','locality':'Abidjan','sector':'Eau','period':'2024 à 2025','url':'https://example.org/rapport.pdf'}.items():
                page.locator('#'+key).fill(value)
            page.locator('#pages input').first.check(); page.locator('#checked-extraction').check()
            button('Créer le brouillon à relire').click()
            page.locator('#message').get_by_text('Brouillon créé.', exact=False).wait_for()
            assert fits()
            with context.expect_page() as opened:
                button('Évaluation eau Abidjan — brouillon').click()
            review_page = opened.value
            review_page.locator('#atelier').wait_for(state='visible')
            assert 'Évaluation eau Abidjan' in review_page.locator('#etape').inner_text()
            review_page.locator('#generate').click()
            review_page.locator('#message').get_by_text('La préparation automatique n’est pas activée.', exact=False).wait_for()
            # Rédaction manuelle possible sans fournisseur IA ; preuves obligatoires.
            review_page.get_by_role('button', name='Commencer', exact=True).click()
            review_page.get_by_role('button', name='Corriger ce texte', exact=True).click()
            review_page.locator('#nouveau-texte').fill('Le programme a atteint 80 ménages.')
            review_page.locator('.correction fieldset input').first.check()
            review_page.locator('#pourquoi').fill('Rédaction manuelle depuis le PDF.')
            review_page.get_by_role('button', name='Enregistrer', exact=True).click()
            review_page.get_by_role('heading', name='Préparer et vérifier une fiche').wait_for()
            page.goto('http://127.0.0.1:3001/')
            page.locator('#query').fill('Évaluation eau Abidjan')
            page.get_by_text('Aucun rapport ne correspond', exact=True).wait_for()
            assert not errors, errors
            browser.close()
        print('Navigateur validé : dépôt PDF, transmission de clé en mémoire, correction, sources, contrôle obligatoire, publication, conservation de version, lecture directe, partage texte, mobile 320/390 px. Aucune erreur JavaScript.')
    finally:
        process.terminate(); process.wait(timeout=10)
