"""Écrit nombres, heures et unités en toutes lettres : les moteurs se trompent sur les accords et certaines unités (« 1 lampe », « 1013 hPa »)."""
import re
from num2words import num2words

UNITES = {'°C': 'degré', '°': 'degré', '%': 'pour cent', 'km/h': 'kilomètre heure', 'kWh': 'kilowattheure', 'kW': 'kilowatt', 'W': 'watt', 'mm': 'millimètre', 'cm': 'centimètre',
          'km': 'kilomètre', 'm²': 'mètre carré', '€': 'euro', 'hPa': 'hectopascal', 'min': 'minute', 'lx': 'lux'}
INVARIABLES = {'%', 'lx'}
FEMININS = r'minutes?|heures?|secondes?|lampes?|lumières?|pièces?|fenêtres?|portes?|prises?|fois'
MOIS = 'janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre'

def entier(n, feminin=False):
    t = num2words(int(n), lang='fr')
    return t + 'e' if feminin and re.search(r'(^|[ -])un$', t) else t

def nombre(signe, e, d=None):
    t = entier(e)
    if d: t += ' virgule ' + ' '.join(['zéro'] * (len(d) - len(d.lstrip('0')))) + (' ' if d.startswith('0') and d.strip('0') else '') + (entier(d) if d.strip('0') else '')
    return ('moins ' if signe else '') + t.strip()

def heure(h, m):
    H = {0: 'minuit', 12: 'midi'}.get(int(h)) or entier(h, True) + (' heure' if int(h) == 1 else ' heures')
    return H + (' ' + entier(m, True) if int(m or 0) else '')

def en_lettres(t):
    t = re.sub(r'(?<![\w.])v?\d+(?:\.\d+){2,}(?![\w.]*\d)', lambda m: m[0].replace('.', ' point '), t)      # numéro de version (« 2.5.5 »)
    t = re.sub(r'(?<=\d)[\u202f\u00a0 ](?=\d{3}\b)', '', t)
    t = re.sub(r'\b(0?[1-9]|[12]\d|3[01])/(0?[1-9]|1[0-2])(?:/(\d{4}))?\b',
               lambda m: ' '.join(filter(None, ['1er' if int(m[1]) == 1 else m[1], MOIS.split('|')[int(m[2]) - 1], m[3]])), t)
    t = re.sub(r'\b([01]?\d|2[0-3])\s?(?::|h)\s?([0-5]\d)\b|\b([01]?\d|2[0-3])\s?h\b', lambda m: heure(m[1] or m[3], m[2]), t)
    t = re.sub(rf'\b1er(?= ({MOIS}))', 'premier', t); t = re.sub(r'\b1(er|re|ère)\b', lambda m: 'premier' if m[1] == 'er' else 'première', t)
    t = re.sub(r'\b(\d+)(e|ème)\b', lambda m: num2words(int(m[1]), lang='fr', to='ordinal'), t)
    u = '|'.join(re.escape(x) for x in sorted(UNITES, key=len, reverse=True))
    def unite(m):
        pluriel = int(m[2]) >= 2 and m[4] not in INVARIABLES and m[4] != '%'
        mot = UNITES[m[4]]; mot = ' '.join(w + 's' for w in mot.split()) if pluriel and m[4] == 'm²' else mot.replace(' heure', 's heure') if pluriel and m[4] == 'km/h' else mot + 's' * pluriel
        return nombre(m[1], m[2], m[3]) + ' ' + mot
    t = re.sub(rf'(?<!\w)(-|−)?(\d+)(?:[.,](\d+))?\s?({u})(?!\w)', unite, t)
    t = re.sub(rf'(?<!\w)(-|−)?(\d+)(?:[.,](\d+))?(?=(\s(?:{FEMININS})\b)?)', lambda m: entier(m[2], True) if m[4] and not m[3] and not m[1] else nombre(m[1], m[2], m[3]), t)
    return re.sub(r'(?<=[^\W\d_])?\d+', lambda m: ' ' + entier(m[0]) + ' ', t).replace('  ', ' ').strip()      # chiffres collés (« T2 »)
