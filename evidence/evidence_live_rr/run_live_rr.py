import os, sys, time, uuid, json, subprocess, traceback, hashlib
from pathlib import Path
import psycopg
import run_full as lab
ROOT=Path(__file__).resolve().parent
lab.PORT=55485
log=(ROOT/'live_run.log').open('w',encoding='utf-8',buffering=1)
results=[]
def say(s=''):
    print(s,flush=True); log.write(str(s)+'\n')
def begin(title):
    os.system('cls')
    say('\n'+title)
    say(time.strftime('%Y-%m-%d %H:%M:%S %z')+' | PostgreSQL '+version+' | 127.0.0.1:55485')
def q(c,label,sql,args=None):
    if args:
        shown=sql % tuple(repr(str(x)) if isinstance(x,uuid.UUID) else x for x in args)
    else: shown=sql
    say(f'{label}> {shown}')
    try:
        cur=c.execute(sql,args)
        rows=cur.fetchall() if cur.description else None
        say('    '+(str(rows) if rows is not None else str(cur.statusmessage)))
        return rows
    except psycopg.Error as e:
        say(f'    ERROR {e.sqlstate}: {e.diag.message_primary}')
        raise
def state():
    return lab.audit()
def capture(name):
    time.sleep(.5)
    r=subprocess.run(['powershell.exe','-NoProfile','-Command', "& ([scriptblock]::Create([IO.File]::ReadAllText('"+str(ROOT/'capture.ps1')+"'))) -Output '"+str(ROOT/(name+'.png'))+"'"],capture_output=True,text=True)
    say('CAPTURE '+name+': '+(r.stdout.strip() if r.returncode==0 else 'FAILED '+r.stderr.strip()[:250]))
def reset():
    with lab.connect() as c,c.transaction():
        c.execute('TRUNCATE full11.ledger_entries, full11.transfers, full11.request_keys, full11.accounts')
        c.execute('INSERT INTO full11.accounts VALUES (1,150000,150000),(2,0,0),(3,0,0)')
def overlap(level,name):
    reset(); begin(name+' | '+level)
    a,b=lab.connect(),lab.connect()
    x,y=uuid.uuid5(uuid.NAMESPACE_URL,name+'-a'),uuid.uuid5(uuid.NAMESPACE_URL,name+'-b')
    try:
        say(f'T1 backend PID={a.info.backend_pid}; T2 backend PID={b.info.backend_pid}')
        q(a,'T1','BEGIN ISOLATION LEVEL '+level)
        q(b,'T2','BEGIN ISOLATION LEVEL '+level)
        assert q(a,'T1','SELECT balance FROM full11.accounts WHERE id=1')==[(150000,)]
        assert q(b,'T2','SELECT balance FROM full11.accounts WHERE id=1')==[(150000,)]
        q(a,'T1','SELECT full11.move(5,%s,1,2,100000)',(x,))
        q(a,'T1','COMMIT')
        val=q(b,'T2','SELECT balance FROM full11.accounts WHERE id=1')[0][0]
        assert val==(50000 if level=='READ COMMITTED' else 150000)
        err=None
        try: q(b,'T2','SELECT full11.move(5,%s,1,3,100000)',(y,))
        except psycopg.Error as e: err=e.sqlstate
        assert err==('P0001' if level=='READ COMMITTED' else '40001'),err
        q(b,'T2','ROLLBACK')
        capture(name+'_conflict')
        begin(name+' | fresh transaction and audit')
        q(b,'T2','BEGIN ISOLATION LEVEL '+level)
        assert q(b,'T2','SELECT balance FROM full11.accounts WHERE id=1')==[(50000,)]
        try: q(b,'T2','SELECT full11.move(5,%s,1,3,100000)',(y,))
        except psycopg.Error as e: assert e.sqlstate=='P0001'
        else: raise AssertionError('expected insufficient funds')
        q(b,'T2','ROLLBACK')
        q(a,'T1','BEGIN ISOLATION LEVEL '+level)
        assert q(a,'T1','SELECT full11.move(5,%s,1,2,100000)',(x,))==[('already_processed',)]
        q(a,'T1','COMMIT')
        q(a,'Audit','SELECT id,balance FROM full11.accounts ORDER BY id')
        z=state(); say('Audit: '+str(z))
        assert z['s0']==z['s1']==150000 and all(z[k]==0 for k in ['drift','negative','mismatch','bad_keys','bad_ledger']) and z['keys']==z['commits']==1 and z['entries']==2,z
        results.append(dict(case=name,isolation=level,t2_snapshot=val,first_sqlstate=err,fresh_sqlstate='P0001',**z))
        capture(name+'_audit')
    finally:
        a.close(); b.close()
def skew(level,name):
    begin(name+' | '+level+' | additional aggregate reserve invariant')
    with lab.connect() as c:
        c.execute('DROP TABLE IF EXISTS public.reserve_demo')
        c.execute('CREATE TABLE public.reserve_demo(id int PRIMARY KEY,balance int NOT NULL CHECK(balance>=0))')
        c.execute('INSERT INTO public.reserve_demo VALUES (1,100),(2,100),(3,0),(4,0)')
    a,b=lab.connect(),lab.connect()
    try:
        say(f'T1 backend PID={a.info.backend_pid}; T2 backend PID={b.info.backend_pid}')
        q(a,'T1','BEGIN ISOLATION LEVEL '+level); q(b,'T2','BEGIN ISOLATION LEVEL '+level)
        sql='SELECT sum(balance) FROM reserve_demo WHERE id IN (1,2)'
        assert q(a,'T1',sql)==q(b,'T2',sql)==[(200,)]
        say('Business rule: reserve sum >= 100. Both independently approve 100.')
        q(a,'T1','UPDATE reserve_demo SET balance=balance-100 WHERE id=1')
        q(a,'T1','UPDATE reserve_demo SET balance=balance+100 WHERE id=3')
        err=None
        try:
            q(b,'T2','UPDATE reserve_demo SET balance=balance-100 WHERE id=2')
            q(b,'T2','UPDATE reserve_demo SET balance=balance+100 WHERE id=4')
            q(a,'T1','COMMIT')
            q(b,'T2','COMMIT')
        except psycopg.Error as e:
            err=e.sqlstate
            a.execute('ROLLBACK'); b.execute('ROLLBACK')
        with lab.connect() as c:
            z=q(c,'Audit','SELECT sum(balance),sum(balance) FILTER (WHERE id IN (1,2)) FROM reserve_demo')[0]
        say(f'Total={z[0]}; reserve={z[1]}; reserve rule satisfied={z[1]>=100}')
        if level=='REPEATABLE READ': assert err is None and z==(200,0)
        else: assert err=='40001' and z==(200,100),(err,z)
        results.append(dict(case=name,isolation=level,sqlstate=err,total=z[0],reserve=z[1]))
        capture(name)
    finally: a.close(); b.close()
try:
    say('Initializing disposable local PostgreSQL cluster (no existing database modified).')
    lab.start()
    with lab.connect() as c: version=c.execute('SHOW server_version').fetchone()[0]
    for lvl,name in [('READ COMMITTED','E12_RC'),('REPEATABLE READ','E12_RR'),('SERIALIZABLE','E12_SER')]:
        overlap(lvl,name)
    skew('REPEATABLE READ','E13_RR')
    skew('SERIALIZABLE','E13_SER')
    (ROOT/'rr_results.json').write_text(json.dumps(results,indent=2),encoding='utf-8')
    say('PASS: all 5 deterministic scenarios; evidence saved.')
    (ROOT/'PASS.txt').write_text('PASS: 5 deterministic scenarios\n')
except Exception:
    say(traceback.format_exc())
    (ROOT/'FAIL.txt').write_text(traceback.format_exc())
    raise
finally:
    try: lab.pg('pg_ctl','-D',lab.CLUSTER/'data','-m','fast','-w','stop')
    except Exception as e: say('STOP: '+str(e))
    log.close()
