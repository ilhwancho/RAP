import sys, re, time, os
sys.path.insert(0, 'tools/adt')
from adt_login import login, csrf_token, HOST
s = login(); tok = csrf_token(s); H = {'x-csrf-token': tok, 'X-sap-adt-sessiontype': 'stateful'}
PKG = 'ZCIH_SO_BO'; D = os.path.dirname(os.path.abspath(__file__)) + '/'
A = 'adtcore:responsible="CB9980000051" adtcore:masterLanguage="EN"'
def create(coll, ct, xml):
    r = s.post(HOST+coll, data=xml.encode(), headers={**H, 'Content-Type': ct}); print('create', coll, r.status_code, r.text[:300] if r.status_code >= 300 else '')
def put(objuri, file):
    r = s.post(HOST+objuri+'?_action=LOCK&accessMode=MODIFY', headers={**H, 'Accept': 'application/*,application/vnd.sap.as+xml;charset=UTF-8;dataname=com.sap.adt.lock.result'})
    lh = re.search(r'<LOCK_HANDLE>(.*?)</LOCK_HANDLE>', r.text).group(1)
    r = s.put(HOST+objuri+'/source/main', params={'lockHandle': lh}, data=open(D+file, encoding='utf-8').read().encode(), headers={**H, 'Content-Type': 'text/plain; charset=utf-8'})
    print('put', objuri, r.status_code, r.text[:300] if r.status_code >= 300 else '')
    s.post(HOST+objuri+'?_action=UNLOCK', params={'lockHandle': lh}, headers=H)
def activate(u, n):
    r = s.post(HOST+'/sap/bc/adt/activation?method=activate&preauditRequested=true', data=f'<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core"><adtcore:objectReference adtcore:uri="{u}" adtcore:name="{n}"/></adtcore:objectReferences>'.encode(), headers={**H, 'Content-Type': 'application/xml'})
    msgs = re.findall(r'<msg [^>]*type="(\w)"[^>]*>.*?<txt>(.*?)</txt>', r.text, re.S); print('activate', n, r.status_code, msgs); return [m for m in msgs if m[0] in 'EA']
step = sys.argv[1]
if step == 'ddls':
    u = '/sap/bc/adt/ddic/ddl/sources/zc_cih_salesordernd'
    if s.get(HOST+u).status_code == 404:
        create('/sap/bc/adt/ddic/ddl/sources', 'application/vnd.sap.adt.ddlSource+xml', f'<ddl:ddlSource xmlns:ddl="http://www.sap.com/adt/ddic/ddlsources" xmlns:adtcore="http://www.sap.com/adt/core" adtcore:name="ZC_CIH_SALESORDERND" adtcore:type="DDLS/DF" adtcore:description="Sales Order non-draft test" {A}><adtcore:packageRef adtcore:name="{PKG}"/></ddl:ddlSource>')
    put(u, 'zc_cih_salesordernd.ddls.asddls'); activate(u, 'ZC_CIH_SALESORDERND')
if step == 'bdef':
    u = '/sap/bc/adt/bo/behaviordefinitions/zc_cih_salesordernd'
    if s.get(HOST+u).status_code == 404:
        create('/sap/bc/adt/bo/behaviordefinitions', 'application/vnd.sap.adt.blues.v1+xml', f'<blue:blueSource xmlns:blue="http://www.sap.com/wbobj/blue" xmlns:adtcore="http://www.sap.com/adt/core" adtcore:name="ZC_CIH_SALESORDERND" adtcore:type="BDEF/BDO" adtcore:description="Sales Order non-draft test" {A}><adtcore:packageRef adtcore:name="{PKG}"/></blue:blueSource>')
    put(u, 'zc_cih_salesordernd.bdef.asbdef'); activate(u, 'ZC_CIH_SALESORDERND')
if step == 'srv':
    u = '/sap/bc/adt/ddic/srvd/sources/zui_cih_so_nd'
    if s.get(HOST+u).status_code == 404:
        create('/sap/bc/adt/ddic/srvd/sources', 'application/vnd.sap.adt.ddic.srvd.v1+xml', f'<srvd:srvdSource xmlns:srvd="http://www.sap.com/adt/ddic/srvdsources" xmlns:adtcore="http://www.sap.com/adt/core" adtcore:name="ZUI_CIH_SO_ND" adtcore:type="SRVD/SRV" srvd:srvdSourceType="S" adtcore:description="Sales Order non-draft test" {A}><adtcore:packageRef adtcore:name="{PKG}"/></srvd:srvdSource>')
    put(u, 'zui_cih_so_nd.srvd.srvdsrv'); activate(u, 'ZUI_CIH_SO_ND')
    b = '/sap/bc/adt/businessservices/bindings/zui_cih_so_nd_o4'
    if s.get(HOST+b).status_code == 404:
        create('/sap/bc/adt/businessservices/bindings', 'application/vnd.sap.adt.businessservices.servicebinding.v2+xml', f'''<srvb:serviceBinding xmlns:srvb="http://www.sap.com/adt/ddic/ServiceBindings" xmlns:adtcore="http://www.sap.com/adt/core" adtcore:name="ZUI_CIH_SO_ND_O4" adtcore:type="SRVB/SVB" adtcore:description="Sales Order non-draft test" {A}><adtcore:packageRef adtcore:name="{PKG}"/><srvb:services srvb:name="ZUI_CIH_SO_ND_O4"><srvb:content srvb:version="0001"><srvb:serviceDefinition adtcore:name="ZUI_CIH_SO_ND"/></srvb:content></srvb:services><srvb:binding srvb:type="ODATA" srvb:version="V4" srvb:category="0"><srvb:implementation adtcore:name="ZUI_CIH_SO_ND_O4"/></srvb:binding></srvb:serviceBinding>''')
    activate(b, 'ZUI_CIH_SO_ND_O4')
    r = s.post(HOST+'/sap/bc/adt/businessservices/odatav4/publishjobs?servicename=ZUI_CIH_SO_ND_O4&serviceversion=0001', data=b'<adtcore:objectReferences xmlns:adtcore="http://www.sap.com/adt/core"><adtcore:objectReference adtcore:type="SCSB/SVB" adtcore:name="ZUI_CIH_SO_ND_O4"/></adtcore:objectReferences>', headers={**H, 'Content-Type': 'application/xml'})
    print('publish', r.status_code, r.text[:300])
if step == 'meta':
    for i in range(10):
        r = s.get(HOST+'/sap/opu/odata4/sap/zui_cih_so_nd_o4/srvd/sap/zui_cih_so_nd/0001/$metadata')
        print('metadata', r.status_code, len(r.text))
        if r.status_code == 200: break
        print(r.text[:300]); time.sleep(30)
    m = r.text; print('IsActiveEntity' in m, 'selectByFilter' in m)
    i = m.find('EntityType Name="SalesOrderType"'); print(m[i:i+250]); i = m.find('Action Name="selectByFilter"'); print(m[i:i+500])
