import sys, json
sys.path.insert(0, "/home/user/RAP/tools/adt")
import adt_login

S = adt_login.login()
H = adt_login.HOST
BASE = H + "/sap/opu/odata4/sap/zui_cih_ce_so_o4/srvd/sap/zui_cih_ce_so_o4/0001/"
SEL = "$select=SalesOrderID,CustomerID,OverallStatus,TotalAmount,CurrencyCode"

CASES = [
    "$count=true&$top=3&$skip=0&" + SEL + "&$orderby=SalesOrderID desc",
    "$count=true&$top=2&$skip=2&" + SEL + "&$orderby=SalesOrderID desc",
    "$count=true&$filter=OverallStatus eq 'A' and TotalAmount gt 7000 and CurrencyCode eq 'KRW'&" + SEL,
    "$count=true&$filter=contains(Description,'a') or startswith(CustomerID,'ZCIHN')&$select=SalesOrderID,CustomerID,Description&$top=5",
    "$count=true&$filter=OrderDate ge 2026-01-01&$select=SalesOrderID,OrderDate&$orderby=OrderDate,SalesOrderID&$top=3",
    "$count=true&$search=zcihno&$select=SalesOrderID,Description&$top=5",
    "$count=true&$search=a&$select=SalesOrderID,OverallStatus,Description&$top=5",
    "$count=true&$search=zcih*01&$select=SalesOrderID,CustomerID&$top=5",
    "$count=true&$search=O'Brien%25_x&$select=SalesOrderID&$top=5",
    "$count=true&$search=a&$filter=OverallStatus eq 'O'&$select=SalesOrderID,OverallStatus,CustomerID",
    "$apply=groupby((CustomerID))&$count=true",
    "$apply=groupby((OverallStatus),aggregate(TotalAmount))",
    "$apply=groupby((CustomerID,CurrencyCode),aggregate(TotalAmount))&$orderby=TotalAmount desc&$top=2&$count=true",
    "$count=true&$top=0",
    "$count=true&$filter=SalesOrderID eq '0000000001' or SalesOrderID eq '0000000002'&$select=SalesOrderID",
]

ents = sys.argv[1:] or ["SalesOrderItab", "SalesOrderDb"]
for ent in ents:
    print("=" * 30, ent)
    for q in CASES:
        r = S.get(BASE + ent + "?" + q, headers={"Accept": "application/json"})
        try:
            j = r.json()
        except Exception:
            print(r.status_code, q, r.text[:300]); continue
        if "error" in j:
            print("ERR", r.status_code, q, "\n   ", j["error"].get("message"), [d.get("message") for d in j["error"].get("details", [])][:3])
            continue
        v = j.get("value", [])
        print(r.status_code, q, "| count", j.get("@odata.count"), "| rows", len(v))
        for row in v[:5]:
            print("     ", {k: x for k, x in row.items() if not k.startswith("@")})
