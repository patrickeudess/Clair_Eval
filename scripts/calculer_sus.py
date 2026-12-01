"""Calcul SUS : CSV sans identité, colonnes item1 à item10, réponses de 1 à 5."""
import csv
import json
import statistics
import sys

def calculate(rows):
    scores=[]
    for row in rows:
        values=[int(row[f'item{i}']) for i in range(1,11)]
        if any(v<1 or v>5 for v in values):
            raise ValueError('Chaque réponse doit être un entier de 1 à 5.')
        scores.append(sum(v-1 if i%2==0 else 5-v for i,v in enumerate(values))*2.5)
    if not scores: raise ValueError('Le fichier ne contient aucune réponse.')
    quartiles=statistics.quantiles(scores,n=4,method='inclusive') if len(scores)>1 else [scores[0]]*3
    return {'effectif':len(scores),'scores':scores,'mediane':statistics.median(scores),'q1':quartiles[0],'q3':quartiles[2],'ecart_interquartile':quartiles[2]-quartiles[0],'methode':'quartiles inclusifs'}

if __name__=='__main__':
    try:
        with open(sys.argv[1],newline='',encoding='utf-8-sig') as f: result=calculate(csv.DictReader(f))
        print(json.dumps(result,ensure_ascii=False,indent=2))
    except (IndexError,ValueError,KeyError,OSError) as exc:
        sys.exit('CSV invalide : '+str(exc))
