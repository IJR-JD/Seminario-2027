import ast, io, json, math, operator, re, threading, zipfile
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs
from openpyxl import Workbook, load_workbook
from openpyxl.styles import Font, PatternFill

SCHEMA = {'Finance': [('budget', 10000, 50000), ('wage', 100, 500)], 'Operations': [('machines', 3, 8), ('workers', 6, 16), ('materials', 100, 200)], 'Sales': [('price', 100, 500), ('demand', 60, 200)]}
BASE = Path(__file__).resolve().parent
ROOMS, LOCK = {}, threading.RLock()
OPS = {ast.Add:operator.add,ast.Sub:operator.sub,ast.Mult:operator.mul,ast.Div:operator.truediv,ast.USub:operator.neg,ast.UAdd:operator.pos}

def default_room():
    return {'revision':0,'roles':{r:{k:v for k,v,m in fields} for r,fields in SCHEMA.items()},'versions':{r:0 for r in SCHEMA},'history':[]}

def calculate(roles):
    f,o,s = (roles[r] for r in SCHEMA)
    capacity=min(o['machines']*20,o['workers']*10,o['materials'])
    sold=min(capacity,s['demand']); stock=capacity-sold
    costs=o['machines']*700+o['workers']*f['wage']+o['materials']*15
    revenue=sold*s['price']; cash=f['budget']-costs+revenue
    return dict(produced=capacity,sold=sold,stock=stock,costs=costs,revenue=revenue,profit=revenue-costs,cash=cash,overbudget=costs>f['budget'],healthy=costs<=f['budget'] and revenue>=costs,unmet=s['demand']-sold)

def snapshot(room):
    return {**room,'metrics':calculate(room['roles'])}

def workbook(role, values=None):
    w=Workbook(); s=w.active; s.title=role
    s.append(['Parameter','Value','Maximum']); fields=SCHEMA[role]
    for key,default,maximum in fields:s.append([key,default if values is None else values[key],maximum])
    for c in s[1]:c.font=Font(bold=True,color='FFFFFF');c.fill=PatternFill('solid',fgColor='173B4A')
    for c in s['B'][1:]:c.fill=PatternFill('solid',fgColor='DDF5ED')
    s.column_dimensions['A'].width=25;s.column_dimensions['B'].width=18;s.column_dimensions['C'].width=18
    s.freeze_panes='B2';s['A8']='Edit B cells; formulas + - * / and local B references supported.'
    b=io.BytesIO();w.save(b);return b.getvalue()

def read_workbook(data, role):
    if len(data)>256000:raise ValueError('File too large')
    with zipfile.ZipFile(io.BytesIO(data)) as z:
        if len(z.infolist())>100 or sum(i.file_size for i in z.infolist())>2000000:raise ValueError('Workbook too large')
    w=load_workbook(io.BytesIO(data),read_only=True,data_only=False,keep_links=False)
    try:
        if w.sheetnames!=[role]:raise ValueError('Expected one sheet named '+role)
        s=w[role]; fields=SCHEMA[role]; cells={}; seen=set()
        for i,(key,_,maximum) in enumerate(fields,2):
            if s[f'A{i}'].value!=key:raise ValueError('Unexpected parameter at A'+str(i))
            cells[f'B{i}']=s[f'B{i}'].value
        def value(ref):
            if ref not in cells or ref in seen:raise ValueError('Invalid or cyclic reference '+ref)
            seen.add(ref)
            try:
                v=cells[ref]
                if isinstance(v,str) and v.startswith('='):
                    expr=v[1:].upper().replace('$','')
                    if len(expr)>100:raise ValueError('Formula too long')
                    def visit(n):
                        if isinstance(n,ast.Constant) and type(n.value) in (int,float):return n.value
                        if isinstance(n,ast.Name):return value(n.id)
                        if isinstance(n,ast.BinOp) and type(n.op) in OPS:return OPS[type(n.op)](visit(n.left),visit(n.right))
                        if isinstance(n,ast.UnaryOp) and type(n.op) in OPS:return OPS[type(n.op)](visit(n.operand))
                        raise ValueError('Unsupported formula')
                    v=visit(ast.parse(expr,mode='eval').body)
                if type(v) not in (int,float) or not math.isfinite(v):raise ValueError('Non-numeric input '+ref)
                return v
            finally:seen.remove(ref)
        out={}
        for i,(key,_,maximum) in enumerate(fields,2):
            v=value(f'B{i}')
            if v!=int(v) or not 0<=v<=maximum:raise ValueError('Out of range: '+key)
            out[key]=int(v)
        return out
    finally:w.close()

class Handler(BaseHTTPRequestHandler):
    def send(self,status,body,mime='application/json',filename=None,version=None):
        if mime=='application/json':body=json.dumps(body).encode()
        self.send_response(status);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store')
        if filename:self.send_header('Content-Disposition','attachment; filename="'+filename+'"')
        if version is not None:self.send_header('X-Role-Version',str(version))
        self.end_headers();self.wfile.write(body)
    def params(self):
        u=urlparse(self.path); q=parse_qs(u.query); room=q.get('room',['DEMO'])[0]; role=q.get('role',[''])[0]
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,32}',room):raise ValueError('Invalid room')
        return u.path,q,room,role
    def do_GET(self):
        try:
            path,q,room,role=self.params()
            if path=='/':return self.send(200,(BASE/'index.html').read_bytes(),'text/html; charset=utf-8')
            if path=='/three.module.js' and (BASE/'three.module.js').is_file():return self.send(200,(BASE/'three.module.js').read_bytes(),'text/javascript')
            if path not in ('/state','/template'):return self.send(404,{'error':'Not found'})
            with LOCK:
                if room not in ROOMS and len(ROOMS)>=100:raise ValueError('Room limit')
                r=ROOMS.setdefault(room,default_room())
                if path=='/state':return self.send(200,snapshot(r))
                if role not in SCHEMA:raise ValueError('Invalid role')
                return self.send(200,workbook(role,r['roles'][role]),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',role+'.xlsx',r['versions'][role])
        except Exception as e:self.send(400,{'error':str(e)[:180]})
    def do_POST(self):
        try:
            path,q,room,role=self.params()
            if path!='/upload' or role not in SCHEMA:raise ValueError('Invalid endpoint or role')
            n=int(self.headers.get('Content-Length','0')); version=int(q.get('version',['-1'])[0])
            if not 0<n<=256000:raise ValueError('Invalid file length')
            values=read_workbook(self.rfile.read(n),role)
            with LOCK:
                if room not in ROOMS and len(ROOMS)>=100:raise ValueError('Room limit')
                r=ROOMS.setdefault(room,default_room())
                if r['versions'][role]!=version:return self.send(409,{'error':'Stale revision; download current workbook again'})
                r['roles'][role]=values;r['versions'][role]+=1;r['revision']+=1
                r['history']=(r['history']+[{'revision':r['revision'],'role':role,'values':values}])[-30:]
                return self.send(200,snapshot(r))
        except Exception as e:self.send(400,{'error':str(e)[:180]})

if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=8765);a=p.parse_args()
    print(f'Excel Enterprise 3D: http://{a.host}:{a.port}',flush=True);ThreadingHTTPServer((a.host,a.port),Handler).serve_forever()
