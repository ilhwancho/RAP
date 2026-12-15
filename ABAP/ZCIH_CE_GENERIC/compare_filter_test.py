import sys
sys.path.insert(0, "/home/user/RAP/tools/adt")
import adt_login
S = adt_login.login(); H = adt_login.HOST
SVC = [("managed", "/sap/opu/odata4/sap/zui_cih_salesorder_o4/srvd/sap/zui_cih_salesorder_o4/0001/SalesOrder"),
       ("itab   ", "/sap/opu/odata4/sap/zui_cih_ce_so_o4/srvd/sap/zui_cih_ce_so_o4/0001/SalesOrderItab"),
       ("db+map ", "/sap/opu/odata4/sap/zui_cih_ce_so_o4/srvd/sap/zui_cih_ce_so_o4/0001/SalesOrderDb")]
F = ["SalesOrderID eq '1'", "SalesOrderID eq '0000000001'", "SalesOrderID ge '3'", "SalesOrderID ne '2' and SalesOrderID le '4'",
     "not (SalesOrderID lt '5')", "CustomerID eq '10100001'", "SalesOrderID eq '1' or CustomerID eq 'ZCIHNOLIM'",
     "contains(Description,'eml')", "contains(Description,'EML')", "startswith(CustomerID,'zcih')", "endswith(Description,'demo')",
     "TotalAmount gt 7000 and CurrencyCode eq 'KRW'", "TotalAmount eq 6000 and CurrencyCode eq 'KRW'",
     "OrderDate ge 2026-11-04", "Description eq null", "Description ne null", "OverallStatus eq 'A' and (CustomerID eq 'ZCIHTEST01' or TotalAmount lt 7000 and CurrencyCode eq 'KRW')"]
for f in F:
    out = []
    for name, url in SVC:
        r = S.get(H + url + "?$select=SalesOrderID&$orderby=SalesOrderID&$filter=" + f, headers={"Accept": "application/json"})
        j = r.json()
        if "error" in j:
            out.append(f"{name}: ERR {j['error'].get('message')[:60]}")
        else:
            out.append(f"{name}: " + ",".join(x["SalesOrderID"].lstrip("0") for x in j["value"]))
    same = len({o.split(": ",1)[1] for o in out}) == 1
    print(("OK  " if same else "DIFF"), f)
    for o in out: print("      ", o)
