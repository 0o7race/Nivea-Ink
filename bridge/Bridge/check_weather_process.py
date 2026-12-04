import json,os,secrets,socket,sys,subprocess,tempfile,time
from pathlib import Path
from test_m5 import wire
with tempfile.TemporaryDirectory() as tmp:
 with socket.socket() as s:
  s.bind(('127.0.0.1',0));port=s.getsockname()[1]
 key=secrets.token_urlsafe(32);folder=Path(tmp)/'weather'
 env={**os.environ,'NIVEA_BRIDGE_PAIRING_KEY':key}
 p=subprocess.Popen([sys.executable,'-B','bridge.py','--stop-on-stdin','--no-media','--port',str(port),'--github-config',str(Path(tmp)/'absent'),'--codex-home',tmp,'--weather-dir',str(folder)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env)
 try:
  for i in range(45):
   try:
    raw=wire(('127.0.0.1',port),key,'weather/current')
    if b'200' in raw.splitlines()[0]:break
   except OSError:pass
   if p.poll() is not None:break
   time.sleep(1)
  print('alive',p.poll() is None,'files',[f.name for f in folder.glob('*')])
  if p.poll() is None:
   raw=wire(('127.0.0.1',port),key,'weather/current');print(raw.splitlines()[0])
   if b'200' not in raw.splitlines()[0]:raise SystemExit('FAIL real process')
   assert subprocess.run([sys.argv[1]],input=raw,capture_output=True).returncode==0
   snap=json.loads(wire(('127.0.0.1',port),key,'snapshot').split(b'\r\n\r\n',1)[1])
   assert snap['modules']['weather.current']['status']=='live'
   print('PASS standalone Bridge process, real weather Snapshot and W1 host projection')
  else: raise SystemExit('early exit')
 finally:
  stdout,stderr=p.communicate(b'stop\n' if p.poll() is None else None,timeout=40)
  print('exit',p.returncode,'stderr length',len(stderr));print('exception categories', [w for w in ('RuntimeError','OSError','KeyError','ImportError','Traceback','ValueError','unrecognized arguments') if w.encode() in stderr])
 assert p.returncode==0
