"""Extraction des nombres d'un texte français, en chiffres ou en lettres.

Trois familles restent distinctes : quantité (« 25 »), rang (« 2e ») et pourcentage (« 25 % »).
« un » et « une » isolés sont des articles et sont ignorés. Les fractions en lettres
(moitié, tiers, quart) ne sont pas reconnues.
"""
import re
import unicodedata
from decimal import Decimal

UNITS = {w: i for i, w in enumerate(
    'deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize'.split(), 2)}
TENS = {'vingt': 20, 'trente': 30, 'quarante': 40, 'cinquante': 50, 'soixante': 60,
        'septante': 70, 'octante': 80, 'huitante': 80, 'nonante': 90}
SCALES = {'mille': 10**3, 'mil': 10**3, 'million': 10**6, 'millions': 10**6, 'milliard': 10**9, 'milliards': 10**9}
ORDINALS = {'premier': 1, 'premiere': 1, 'second': 2, 'seconde': 2, 'deuxieme': 2, 'troisieme': 3,
            'quatrieme': 4, 'cinquieme': 5, 'sixieme': 6, 'septieme': 7, 'huitieme': 8, 'neuvieme': 9,
            'dixieme': 10, 'onzieme': 11, 'douzieme': 12, 'treizieme': 13, 'quatorzieme': 14,
            'quinzieme': 15, 'seizieme': 16, 'vingtieme': 20, 'trentieme': 30, 'quarantieme': 40,
            'cinquantieme': 50, 'soixantieme': 60, 'centieme': 100, 'millieme': 1000}
ORDINALS |= {w + 's': n for w, n in ORDINALS.items()}

SPACE = ' \t  '
# Chiffres avec milliers séparés (« 12 500 »), sinon entier ou décimal ; suffixe de rang facultatif.
TOKEN = re.compile(
    r'(?P<num>(?<!\w)(?:[0-9]{1,3}(?:[   ][0-9]{3})+(?![0-9])|[0-9]+)(?:[.,][0-9]+)?)'
    r'(?P<rank>(?:ers?|eres?|re|e|es|emes?|nde?s?)\b)?|(?P<word>[^\W\d_]+)')
PERCENT = re.compile(rf'[{SPACE}]*(?:%|pour[{SPACE}]*cents?\b)')


def _tokens(text):
    text = ''.join(c for c in unicodedata.normalize('NFD', text.lower()) if unicodedata.category(c) != 'Mn')
    return text, list(TOKEN.finditer(text))


def _label(value, suffix=''):
    return format(Decimal(value).normalize(), 'f') + suffix


def _at(words, i):
    return words[i] if i < len(words) else ''


def _run(text, tokens, start):
    """Mots reliés seulement par espaces ou traits d'union depuis `start`."""
    words = []
    for i in range(start, min(len(tokens), start + 20)):
        if not tokens[i]['word']:
            break
        if i > start and not re.fullmatch(rf'[{SPACE}\n\r]+|-', text[tokens[i - 1].end():tokens[i].start()]):
            break
        words.append(tokens[i]['word'])
    return words


# Les fonctions suivantes rendent (valeur, mots consommés), ou (0, 0) sans nombre.
def _unit(w, i, with_un=False):
    if with_un and _at(w, i) in ('un', 'une'):
        return 1, 1
    if _at(w, i) == 'dix' and _at(w, i + 1) in ('sept', 'huit', 'neuf'):
        return 10 + UNITS[_at(w, i + 1)], 2
    return (UNITS[_at(w, i)], 1) if _at(w, i) in UNITS else (0, 0)


def _below_hundred(w, i):
    if _at(w, i) == 'quatre' and _at(w, i + 1) in ('vingt', 'vingts'):
        rest, used = _unit(w, i + 2, with_un=True)
        return 80 + rest, 2 + used
    if _at(w, i) in TENS:
        tens, limit = TENS[_at(w, i)], 19 if _at(w, i) == 'soixante' else 9
        if _at(w, i + 1) == 'et':
            if _at(w, i + 2) in ('un', 'une'):
                return tens + 1, 3
            if limit == 19 and _at(w, i + 2) == 'onze':
                return tens + 11, 3
        rest, used = _unit(w, i + 1, with_un=True)
        return (tens + rest, 1 + used) if rest <= limit else (tens, 1)
    return _unit(w, i)


def _below_thousand(w, i):
    head, used = _unit(w, i)
    if _at(w, i + used) in ('cent', 'cents') and head < 10:
        rest, more = _below_hundred(w, i + used + 1)
        if not more and _at(w, i + used + 1) in ('un', 'une'):
            rest, more = 1, 1
        return (head or 1) * 100 + rest, used + 1 + more
    return _below_hundred(w, i)


def _words(w):
    """Plus long nombre en lettres au début de `w`."""
    total, i, last = 0, 0, 10**12
    while i < len(w):
        value, used = _below_thousand(w, i)
        if not used and w[i] in ('un', 'une') and (_at(w, i + 1) in SCALES or (i and w[i - 1] in ('mille', 'mil'))):
            value, used = 1, 1
        scale = SCALES.get(_at(w, i + used))
        if scale and scale < last:
            total, i, last = total + (value or 1) * scale, i + used + 1, scale
            continue
        return total + value, i + used
    return total, i


def numbers(text):
    text, tokens = _tokens(text)
    found, i = set(), 0
    while i < len(tokens):
        token = tokens[i]
        if token['num']:
            value = Decimal(re.sub(r'[   ]', '', token['num']).replace(',', '.'))
            if token['rank']:
                found.add(_label(value, 'e'))
                i += 1
                continue
            if i + 1 < len(tokens) and tokens[i + 1]['word'] in SCALES and re.fullmatch(
                    rf'[{SPACE}\n\r]+', text[token.end():tokens[i + 1].start()]):
                i += 1
                value *= SCALES[tokens[i]['word']]
        elif token['word'] in ORDINALS:
            found.add(_label(ORDINALS[token['word']], 'e'))
            i += 1
            continue
        else:
            value, used = _words(_run(text, tokens, i))
            if not used:
                i += 1
                continue
            i += used - 1
        percent = PERCENT.match(text, tokens[i].end())
        found.add(_label(value, ' %' if percent else ''))
        i += 1
        # Ne pas relire « cent » de « pour cent » comme le nombre 100.
        while percent and i < len(tokens) and tokens[i].start() < percent.end():
            i += 1
    return sorted(found)
