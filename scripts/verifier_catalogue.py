"""Tests de navigation du catalogue sur l’instance locale, sans écriture de données."""
from playwright.sync_api import sync_playwright, expect

with sync_playwright() as p:
    browser=p.chromium.launch(executable_path='/usr/bin/chromium',headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1365,'height':900})
    errors=[]
    page.on('pageerror',lambda error:errors.append(str(error)))
    page.goto('http://127.0.0.1:3000/')
    expect(page.locator('.report-card')).to_have_count(10)
    page.locator('#query').fill('cantines')
    expect(page.locator('.report-card')).to_have_count(3)
    page.locator('#year').select_option('2025')
    expect(page.locator('.report-card')).to_have_count(1)
    page.reload()
    expect(page.locator('.report-card')).to_have_count(1)
    page.locator('#reset').click()
    page.get_by_role('button',name='Santé',exact=True).click()
    expect(page.locator('.report-card')).to_have_count(4)
    page.locator('#organisation').select_option('PAM')
    page.get_by_text('Aucun rapport ne correspond').wait_for()
    page.get_by_role('button',name='Effacer les filtres').click()
    expect(page.locator('.report-card')).to_have_count(10)
    page.locator('#query').fill('evaluation')
    page.locator('#type').select_option('Évaluation')
    expect(page.locator('.report-card')).to_have_count(4)
    page.locator('#reset').click()
    page.locator('#zone').select_option('Poro')
    expect(page.locator('.report-card')).to_have_count(2)
    page.locator('#reset').click()
    page.locator('#type').select_option('Étude de situation')
    expect(page.locator('.report-card')).to_have_count(2)
    page.locator('#reset').click()
    page.locator('#sort').select_option('oldest')
    assert '2018' in page.locator('.report-card').first.inner_text()
    page.locator('#status').select_option('unavailable')
    expect(page.locator('.report-card')).to_have_count(9)
    page.locator('#reset').click()
    for width in [320,390,768,1365]:
        page.set_viewport_size({'width':width,'height':900})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
    page.get_by_role('link',name='Cantines scolaires : évaluation à mi-parcours du programme 2020–2026',exact=True).click()
    page.get_by_role('heading',name='À propos du document').wait_for()
    assert page.get_by_role('link',name='Consulter la source officielle').get_attribute('href').startswith('https://www.wfp.org/')
    for width in [320,390,768,1365]:
        page.set_viewport_size({'width':width,'height':900})
        assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), width
    page.goto('http://127.0.0.1:3000/rapports/eau-assainissement')
    page.get_by_text('Aucune fiche simplifiée n’est encore publiée',exact=False).wait_for()
    assert page.get_by_role('link',name='Ouvrir le document (PDF)').get_attribute('href').startswith('https://www.unicef.org/')
    assert not errors,errors
    browser.close()
print('Catalogue vérifié : recherche accentuée/non accentuée, filtres combinés, remise à zéro, tri, URL persistante, notices, liens et 4 largeurs écran.')
