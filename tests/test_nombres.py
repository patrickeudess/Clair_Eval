import pytest
from app.nombres import numbers

@pytest.mark.parametrize('text,expected',[
    ('vingt-cinq jours',['25']),
    ('Vingt et un élèves, vingt et une écoles',['21']),
    ('soixante et onze',['71']),('soixante-dix-sept',['77']),
    ('quatre-vingts',['80']),('quatre-vingt-un',['81']),('quatre-vingt-dix-neuf',['99']),
    ('cent un',['101']),('deux cent trente',['230']),('mille un',['1001']),
    ('deux mille vingt-quatre',['2024']),
    ('trois millions deux cent mille',['3200000']),('un million',['1000000']),
    ('2,5 millions',['2500000']),('2 milliards',['2000000000']),
    ('12 500 élèves',['12500']),('12 500 élèves',['12500']),('12 500',['12500']),
    ('en 2024 150 écoles',['150','2024']),('2021-2026',['2021','2026']),
    ('25kg',['25']),('3,50',['3.5']),('100',['100']),
    ('deuxième année',['2e']),('2e année',['2e']),('2ème année',['2e']),('1er mars',['1e']),
    ('phase 2, deuxième année',['2','2e']),
    ('25 %',['25 %']),('25%',['25 %']),('vingt-cinq pour cent',['25 %']),('cent pour cent',['100 %']),
    ('54,0 % et 25 jours',['25','54 %']),
    ('deux, trois ou quatre',['2','3','4']),('dix et vingt',['10','20']),
    ('une école et un élève',[]),('la dixième',['10e']),('aucun nombre',[]),('',[]),
])
def test_numbers(text,expected):
    assert numbers(text)==expected


@pytest.mark.parametrize('n,text',[(16,'seize'),(17,'dix-sept'),(70,'soixante-dix'),(79,'soixante-dix-neuf'),
    (90,'quatre-vingt-dix'),(91,'quatre-vingt-onze'),(200,'deux cents'),(999,'neuf cent quatre-vingt-dix-neuf'),
    (1999,'mille neuf cent quatre-vingt-dix-neuf')])
def test_words_match_digits(n,text):
    assert numbers(text)==numbers(str(n))==[str(n)]
