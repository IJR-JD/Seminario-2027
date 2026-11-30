import io, json, threading, unittest, urllib.request, urllib.error
from http.server import ThreadingHTTPServer
from openpyxl import load_workbook
from server import Handler, calculate, default_room, read_workbook, workbook

def edited(role, updates):
    w=load_workbook(io.BytesIO(workbook(role)))
    for k,v in updates.items():w.active[k]=v
    b=io.BytesIO();w.save(b);return b.getvalue()

class QA(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.http=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=cls.http.serve_forever,daemon=True).start();cls.url='http://127.0.0.1:'+str(cls.http.server_port)
    @classmethod
    def tearDownClass(cls):cls.http.shutdown();cls.http.server_close()
    def req(self,path,data=None):
        try:
            with urllib.request.urlopen(self.url+path,data=data,timeout=4) as r:return r.status,r.read()
        except urllib.error.HTTPError as e:return e.code,e.read()
    def test_01_baseline(self):
        m=calculate(default_room()['roles']);self.assertEqual((m['produced'],m['sold'],m['cash'],m['profit']),(60,60,11800,1800))
    def test_02_formula(self):self.assertEqual(read_workbook(edited('Operations',{'B2':'=2+2','B3':'=B2*2'}),'Operations')['workers'],8)
    def test_03_bad(self):
        for v in ['=B2', '=SUM(B3:B4)', -1, 9, 2.5, 'foo']:
            with self.subTest(v=v),self.assertRaises(Exception):read_workbook(edited('Operations',{'B2':v}),'Operations')
    def test_04_role(self):
        with self.assertRaises(ValueError):read_workbook(workbook('Finance'),'Sales')
    def test_05_multiplayer(self):
        q='?room=QA'; _,before=self.req('/state'+q);self.assertEqual(json.loads(before)['revision'],0)
        status,raw=self.req('/template'+q+'&role=Operations');self.assertEqual(status,200);self.assertEqual(read_workbook(raw,'Operations')['machines'],3)
        status,raw=self.req('/upload'+q+'&role=Operations&version=0',edited('Operations',{'B2':5,'B3':'=B2*2'}));self.assertEqual(status,200);self.assertEqual(json.loads(raw)['metrics']['produced'],100)
        status,raw=self.req('/upload'+q+'&role=Sales&version=0',edited('Sales',{'B3':90}));self.assertEqual(status,200);m=json.loads(raw)['metrics'];self.assertEqual((m['sold'],m['stock'],m['cash']),(90,10,13000))
        self.assertEqual(self.req('/upload'+q+'&role=Operations&version=0',workbook('Operations'))[0],409)
        self.assertEqual(self.req('/upload'+q+'&role=Sales&version=1',b'not an xlsx')[0],400)
        self.assertEqual(json.loads(self.req('/state'+q)[1])['revision'],2)
        self.assertEqual(json.loads(self.req('/state?room=OTHER')[1])['revision'],0)
    def test_06_budget(self):
        r=default_room();r['roles']['Finance']['budget']=100;self.assertTrue(calculate(r['roles'])['overbudget'])
if __name__=='__main__':unittest.main(verbosity=2)
