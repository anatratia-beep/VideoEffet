"""Build the web catalogue metadata from the actual engine catalogue."""
import json
from pathlib import Path
from catalogue_descriptions import DESCRIPTIONS,SKILL_DETAILS
from build_catalogue import SKILLS
root=Path(__file__).resolve().parents[1]; out=root/'docs/catalogue'
data=json.loads((root/'effects/catalog.json').read_text())
positions=json.loads((out/'poster-positions.json').read_text())
items=[]
for e in data['effects']:
    id=e['id'];desc,use=DESCRIPTIONS[id];params=e['defaults'].copy()
    if 'assets' in e['needs']:params['assets']=['visuel-1.png','visuel-2.png']
    plan={'effects':[{'type':id,'start':0.4,'end':3.9,'params':params}]}
    req={'mask':'masque vidéo synchronisé (blanc = sujet)','face':'suivi du visage confirmé','assets':'visuels autorisés fournis','audio':'piste audio source'}
    prompt=f"Applique uniquement l’effet {e['label']} ({id}) de 0,4 à 3,9 secondes. {desc} Préserve le contenu source."
    if e['needs']:prompt+=' Préparer : '+', '.join(req[x] for x in e['needs'])+'.'
    items.append({**e,'description':desc,'use':use,'prompt':prompt,'plan':plan,'duration':4,'type':'effect','poster':positions['positions'][id]})
for id,(label,plan) in SKILLS.items():
    desc,use,prompt,doc=SKILL_DETAILS[id]
    items.append({'id':'skill-'+id,'category':'skill','label':label,'description':desc,'use':use,'prompt':prompt,'doc':doc,'duration':5 if id!='retiming' else 4,'type':'skill','needs':[], 'poster':positions['positions']['skill-'+id]})
assert len(items)==len(positions['positions'])==94
(out/'catalogue-data.js').write_text('window.VIDEOEFFET_CATALOGUE = '+json.dumps({'version':data['version'],'cols':positions['cols'],'rows':positions['rows'],'items':items},ensure_ascii=False,separators=(',',':'))+';\n',encoding='utf-8')
