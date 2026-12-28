"""Data for parity.test.js: the pages as the real Flask app draws them, and the data the program would draw them from.
Usage: python3 -I parity_pages.py <output folder>"""
import base64, json, os, random, sys
sys.path.insert(0,os.path.abspath(os.path.join(os.path.dirname(__file__),'..','..')))
OUT=sys.argv[1]
import config as C
C.TestingConfig.SQLALCHEMY_DATABASE_URI='sqlite://'
from datetime import datetime,timedelta
from app import create_app
from app.extensions import db
from app.models.plan_grant import PlanGrant
from app.models.gold_grant import GoldGrant
from app.models.test import Test
from app.models.result import TestResult
from app.models.user import User
from app.services import desktop as svc
from flask import template_rendered
app=create_app('testing')
app.config['DESKTOP_LICENSE_PRIVATE_KEY']=base64.b64encode(bytes(range(1,33))).decode()
def qs(n,p): return [{'id':i,'question':f'{p} <b>въпрос</b> "{i}" & \'кавички\' за корабоплаване','has_image':i%5==0,'options':[{'letter':'abcd'[k],'text':f'отговор {k} < {i} "x" удължаване','isCorrect':k==i%4,**({'image':'/x.png'} if i==7 and k==1 else {})} for k in range(4)]} for i in range(1,n+1)]
out=[]
with app.app_context():
    db.drop_all(); db.create_all()
    u=User(name='E2E',firstname='Йордан',lastname="О'Нийл",email='e2e@test.bg',password='x',plan='gold',is_active=True,is_admin=False,email_verified=True)
    tests=[Test(title='F2-Cargo BG',level='Operational Level',category='deck',administration='BG',questions_json=json.dumps(qs(80,'Палуба'))),
           Test(title='Engine "ETO" & a very very long title that is longer than 45 characters',level='Management Level',category='engine',administration='',questions_json=json.dumps(qs(20,'Машина')))]
    db.session.add_all([u]+tests); db.session.commit()
    from app.models.test import TestImage
    [db.session.add(TestImage(test_id=t,question_id=i,image_data='aGk=',format='png',storage='db')) for t in (1,2) for i in range(5,21,5)]
    now=datetime.utcnow()
    db.session.add(PlanGrant(user_id=u.id,plan='basic',quota=12,tests_used=0,library_test_id=1,activated_at=now-timedelta(days=5),expires_at=now+timedelta(days=2,hours=3)))
    db.session.add(PlanGrant(user_id=u.id,plan='plus',quota=60,tests_used=0,activated_at=now-timedelta(days=1),expires_at=now+timedelta(days=20)))
    db.session.add(GoldGrant(user_id=u.id,promo_code='GOLDX1',quota=40,test_ids='[1, 2]',department='deck',level='Operational Level',activated_at=now-timedelta(days=5),expires_at=now+timedelta(days=100)))
    rnd=random.Random(3)
    runs=[(1,'test'),(1,'mix'),(2,'simulator'),(1,'mistakes'),(1,'simulator'),(2,'test')]+[(1,'mix')]*8+[(2,'mix')]*3+[(1,'all_mistakes'),(1,'all_mistakes_test'),(1,'all_mistakes_mix'),(1,'all_mistakes_wrong')]
    for n,(tid,typ) in enumerate(runs):
        t=tests[tid-1].get_playable_questions(); a={str(q['id']):(q['id']%4 if (n%2 or rnd.random()<.6) else 0) for q in t}
        from app.services.results import score_answers
        s,to,p,ok=score_answers(t,a,typ)
        db.session.add(TestResult(user_id=u.id,test_id=tid,score=s,total=to,percent=p,passed=ok,answers_json=json.dumps(a),test_type=typ,question_ids_json=json.dumps([q['id'] for q in t]),taken_at=now-timedelta(hours=24-n),user_seq=n+1))
    u.lifetime_test_count=len(runs); db.session.commit()
    dev,tok=svc.pair_device(svc.create_pairing(u),'PC','a'*64)
H={'Authorization':'Bearer '+tok}
seen=[]
def rec(sender,template,context,**k): seen.append((template.name,context))
template_rendered.connect(rec,app)
pages=[]
for lang in ('bg','en'):
  for coll in ('true','false'):
    c=app.test_client(); c.set_cookie('landing_lang',lang); c.set_cookie('sidebarCollapsed',coll)
    c.post('/api/desktop/session',headers=H)
    ctx=c.get('/api/desktop/site/context',headers=H).get_json()
    assert ctx['lang']==lang
    for url in ['/dashboard','/history','/test/1','/test/2','/test/1?shuffle=true','/test/1/mistakes','/test/1/simulator','/test/2/simulator','/all-mistakes','/all-mistakes/1/review','/test/1/all-mistakes','/test/1/all-mistakes?order=mix','/test/1/all-mistakes?order=mistakes']+[f'/result/{i}' for i in list(range(1,7))+[18,20,21]]:
        seen.clear(); r=c.get(url,headers={'X-Maradtest-Nav':'inside'}); assert r.status_code==200,(url,r.status_code,r.headers.get('Location'))
        name,cx=seen[0]; assert r.status_code==200
        pages.append(dict(url=url,lang=lang,cookies={'sidebarCollapsed':coll},name=name,html=r.get_data(as_text=True),
             qids=[q['id'] for q in cx['questions']] if 'questions' in cx else None))
    json.dump({'ctx':ctx,'files':c.get('/api/desktop/site/manifest',headers=H).get_json()['files']},open(os.path.join(OUT,f'ctx-{lang}.json'),'w'))
with app.app_context():
    tp={t.id:svc.test_payload(db.session.get(User,1),t.id) for t in Test.query.all()}
# the same runs solved without internet: first drawn by the program from the old data, then sent and drawn by the server
from app.services.results import score_answers as _score
pending=[]
with app.app_context():
    for n,(tid,typ) in enumerate([(1,'test'),(2,'mix'),(2,'simulator'),(1,'all_mistakes_mix')]):
        t=db.session.get(Test,tid).get_playable_questions(); a={str(q['id']):(q['id']+1)%4 if q['id']%3 else q['id']%4 for q in t}
        sc,to,p,ok=_score(t,a,typ)
        pending.append(dict(client_id=f'c{n}',local_id=n+1,test_id=tid,test_type=typ,answers=a,question_ids=[q['id'] for q in t],duration=60,taken_at=svc.iso(datetime.utcnow()-timedelta(minutes=30-n)),
                            title=db.session.get(Test,tid).title,level=db.session.get(Test,tid).level,score=sc,total=to,percent=p,passed=ok))
c=app.test_client(); c.set_cookie('landing_lang','bg'); c.post('/api/desktop/session',headers=H)
res=c.post('/api/desktop/results',headers=H,json={'results':pending}).get_json()['results']; assert [r['status'] for r in res]==['saved']*4,res
after={}
for url in ['/dashboard','/history','/all-mistakes','/all-mistakes/1/review','/api/history?offset=0&limit=50']:
    r=c.get(url,headers={'X-Maradtest-Nav':'inside'}); assert r.status_code==200; after[url]=r.get_data(as_text=True)
json.dump({'pages':pages,'tests':tp,'pending':pending,'after':after,'result_ids':[r['result_id'] for r in res]},open(os.path.join(OUT,'pages.json'),'w'))
print(len(pages),'pages')
