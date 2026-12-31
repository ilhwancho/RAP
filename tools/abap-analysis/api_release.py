"""객체를 ABAP Cloud 에서 쓸 수 있는지(C1 계약)와 SAP 이 지정한 대체 객체를 Z5U 에서 조회.

사용법: python tools/abap-analysis/api_release.py table:VBAK function:BAPI_SALESORDER_CHANGE cds:I_SalesOrder
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

from bs4 import BeautifulSoup

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "adt"))
from adt_login import HOST, login  # noqa: E402

TYPES = {"table": "TABL/DT", "function": "FUGR/FF", "class": "CLAS/OC", "cds": "DDLS/DF", "bdef": "BDEF/BDO"}


def lookup(s, kind, name):
    r = s.get(HOST + "/sap/bc/adt/repository/informationsystem/search",
              params={"operation": "quickSearch", "query": name, "maxResults": 20})
    r.raise_for_status()
    for o in BeautifulSoup(r.content, "xml").find_all("objectReference"):
        if o["adtcore:name"].upper() == name.upper() and o.get("adtcore:type") == TYPES[kind]:
            a = s.get(HOST + "/sap/bc/adt/apireleases/" + quote(o["adtcore:uri"], safe=""),
                      headers={"Accept": "application/*"})
            a.raise_for_status()
            m = re.search(r'<ars:c1Release ars:contract.*?<ars:status ars:state="(\w+)"', a.text, re.S)
            suc = re.findall(r'<ars:successor [^>]*adtcore:name="([^"]+)"', a.text)
            return {"state": m.group(1) if m else "NO_CONTRACT", "successors": list(dict.fromkeys(suc))}
    return {"state": "NOT_FOUND", "successors": []}


def lookup_all(items):
    s = login()
    items = list(dict.fromkeys(items))
    with ThreadPoolExecutor(4) as p:
        return {f"{k}:{n}": r for (k, n), r in zip(items, p.map(lambda x: lookup(s, *x), items))}


if __name__ == "__main__":
    for k, v in lookup_all([tuple(a.split(":", 1)) for a in sys.argv[1:]]).items():
        print(f"{k:45} {v['state']:22} {', '.join(v['successors'])}")
