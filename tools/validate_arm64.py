"""Build both development images and verify their normal startup with no external feed."""
import json
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
VERSION = '0.7.4-dev.1'
PROBE = """
import json,time,urllib.request
from http.server import BaseHTTPRequestHandler, HTTPServer
from threading import Thread
class Feed(BaseHTTPRequestHandler):
    def do_GET(self):
        body=json.dumps(dict(now=time.time(),messages=1,aircraft=[
            dict(hex='abc123',flight='REPLAY',lat=43,lon=-76,seen=0,seen_pos=0,alt_baro=4000,gs=145,track=80)])).encode()
        self.send_response(200)
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)
server=HTTPServer(('127.0.0.1',19090),Feed)
Thread(target=server.serve_forever,daemon=True).start()
def get(path):
    with urllib.request.urlopen('http://127.0.0.1:8085/'+path,timeout=10) as r:
        return json.load(r)
deadline=time.monotonic()+100
while True:
    try:
        health=get('health')
        if health.get('mode')=='settings_recovery':
            raise RuntimeError('Unexpected recovery mode')
        data=get('data/aircraft.json')
        if health.get('service_status')=='ok' and any(a.get('hex')=='abc123' for a in data['aircraft']):
            break
    except OSError:
        pass
    if time.monotonic()>deadline: raise RuntimeError('No synthetic aircraft within 100 seconds')
    time.sleep(1)
print('PASS: health and local aircraft ingestion',flush=True)
"""
def docker(*args, capture=False):
    return subprocess.run(['docker',*args],cwd=ROOT,check=True,text=True,
                          stdout=subprocess.PIPE if capture else None).stdout

def validate(cpu,ha):
    tag=f'fr24-dump1090-bridge:{VERSION}-{cpu}'
    platform='linux/'+cpu
    docker('buildx','build','--load','--platform',platform,'--progress=plain','-t',tag,'fr24-dump1090')
    info=json.loads(docker('image','inspect',tag,capture=True))[0]
    labels=info['Config']['Labels']
    if (info['Architecture'],labels['io.hass.arch'],labels['io.hass.version'])!=(cpu,ha,VERSION):
        raise RuntimeError('Unexpected platform or Home Assistant labels')
    docker('run','--rm','--network','none','--platform',platform,'--entrypoint','python3',tag,
           '-c','import numpy; from solace.messaging.messaging_service import MessagingService; MessagingService.builder(); print(numpy.__version__)')
    with tempfile.TemporaryDirectory() as tmp:
        options=Path(tmp)/'options.json'
        options.write_text(json.dumps(dict(source='aircraft_json',aircraft_json_url='http://127.0.0.1:19090/data/aircraft.json',enrichment_source='none',dashboard_integration=False)))
        cid=docker('create','--platform',platform,'--network','none','-e','FR24_OPTIONS_PATH=/opt/smoke-options.json',tag,capture=True).strip()
        try:
            docker('cp',str(options),cid+':/opt/smoke-options.json')
            docker('start',cid)
            docker('exec',cid,'python3','-c',PROBE)
            docker('exec',cid,'curl','-fsS','http://127.0.0.1:8085/health')
            docker('stop','-t','20',cid)
            if docker('inspect','-f','{{.State.ExitCode}}',cid,capture=True).strip()=='137':
                raise RuntimeError('Shutdown required SIGKILL')
            print('PASS',tag,flush=True)
        except BaseException:
            docker('logs','--tail','40',cid)
            raise
        finally:
            docker('rm','-f',cid)

if __name__=='__main__':
    for cpu,ha in [('amd64','amd64'),('arm64','aarch64')]:
        validate(cpu,ha)
