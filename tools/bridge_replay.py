"""Run inside fr24-arm64-test:0.1. Mount a bridge analytical export at /history."""
import gzip,json,time,threading,os,math,bisect
from pathlib import Path
from http.server import BaseHTTPRequestHandler,HTTPServer

def load(path):
    with open(path,'rb') as f: compressed=f.read(2)==b'\x1f\x8b'
    with (gzip.open if compressed else open)(path,'rt',encoding='utf-8-sig') as f:
        doc=json.load(f)
    if 'features' in doc:
        records=[f['properties']['record'] for f in doc['features']]
    else: records=list(doc['tracks'].values())
    tracks=[]
    for rec in records:
        groups={}
        for p in rec['samples']:
            if all(type(p.get(k)) in (float,int) and math.isfinite(p[k]) for k in ('lat','lon','t')):
                groups.setdefault(p.get('segment',1),[]).append(p)
        for pts in groups.values():
            pts.sort(key=lambda p:p['t'])
            tracks.append(([p['t'] for p in pts],pts))
    if not tracks: raise ValueError('No timed positions in export')
    return tracks

def snapshot(tracks,at,cycle,now):
    rows=[]; count=0
    for i,(times,points) in enumerate(tracks,1):
        n=bisect.bisect_right(times,at)
        count+=n+cycle*len(times)
        if not n or at-times[n-1]>30: continue
        p=points[n-1]; age=round(at-p['t'],3)
        row=dict(hex=f'~{i:06x}',flight=f'R{i:07d}',lat=p['lat'],lon=p['lon'],seen=age,seen_pos=age,messages=n)
        for k,v in [('alt_baro','alt_baro'),('alt_geom','alt_geom'),('gs','reported_speed_knots'),('track','reported_track_degrees'),('baro_rate','reported_vertical_rate_fpm')]:
            if p.get(v) is not None: row[k]=p[v]
        rows.append(row)
    return dict(now=now,messages=count,aircraft=rows)

def main():
    tracks=load('/history')
    start=min(t[0] for t,_ in tracks); end=max(t[-1] for t,_ in tracks)
    print(f'REPLAY: {len(tracks)} segments, {sum(len(t) for t,_ in tracks)} positions, {end-start:.1f} seconds',flush=True)
    class Feed(BaseHTTPRequestHandler):
        epoch=None
        def log_message(self,*args): pass
        def do_GET(self):
            if self.path!='/data/aircraft.json': return self.send_error(404)
            if Feed.epoch is None: Feed.epoch=time.monotonic()
            cycle,offset=divmod(time.monotonic()-Feed.epoch,end-start+35)
            body=json.dumps(snapshot(tracks,start+offset,int(cycle),time.time())).encode()
            self.send_response(200)
            self.send_header('Content-Type','application/json')
            self.send_header('Content-Length',str(len(body)))
            self.end_headers(); self.wfile.write(body)
    server=HTTPServer(('127.0.0.1',19090),Feed)
    threading.Thread(target=server.serve_forever,daemon=True).start()
    cfg=dict(source='aircraft_json',aircraft_json_url='http://127.0.0.1:19090/data/aircraft.json',aircraft_json_poll_interval=1,enrichment_source='none',dashboard_integration=False)
    for d in ['/data','/config']: Path(d).mkdir(exist_ok=True)
    os.environ['FR24_OPTIONS_PATH']='/tmp/replay-options.json'
    Path(os.environ['FR24_OPTIONS_PATH']).write_text(json.dumps(cfg))
    import bridge_bootstrap
    bridge_bootstrap.main()
if __name__=='__main__': main()
