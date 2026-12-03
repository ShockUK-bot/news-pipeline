"""Insider and 13D study, step 2: build insider events from the SEC "Insider
Transactions Data Sets" (quarterly zips of every Form 3/4/5). READ ONLY.

Keeps Form 4 open market purchases (code P) and sales (code S) of non
derivative securities. One row per issuer ticker, filing date and reporting
owner, with dollars bought and sold and the owner's role.
Usage: insider_build.py ZIP_DIR OUT.pkl
"""
import glob, io, sys, zipfile
import pandas as pd

out = []
for z in sorted(glob.glob(sys.argv[1] + "/*.zip")):
    with zipfile.ZipFile(z) as zf:
        rd = lambda n, cols: pd.read_csv(io.BytesIO(zf.read(n + ".tsv")), sep="\t", usecols=cols, dtype=str, low_memory=False)
        sub = rd("SUBMISSION", ["ACCESSION_NUMBER", "FILING_DATE", "DOCUMENT_TYPE", "ISSUERTRADINGSYMBOL", "AFF10B5ONE"])
        tr = rd("NONDERIV_TRANS", ["ACCESSION_NUMBER", "TRANS_CODE", "TRANS_SHARES", "TRANS_PRICEPERSHARE", "TRANS_ACQUIRED_DISP_CD"])
        ow = rd("REPORTINGOWNER", ["ACCESSION_NUMBER", "RPTOWNERCIK", "RPTOWNER_RELATIONSHIP", "RPTOWNER_TITLE"])
    sub = sub[sub.DOCUMENT_TYPE == "4"]
    tr = tr[tr.TRANS_CODE.isin(["P", "S"])].copy()
    tr["val"] = pd.to_numeric(tr.TRANS_SHARES, errors="coerce") * pd.to_numeric(tr.TRANS_PRICEPERSHARE, errors="coerce")
    tr = tr[(tr.val > 0) & (tr.val < 5e9)]
    a = tr.pivot_table(index="ACCESSION_NUMBER", columns="TRANS_CODE", values="val", aggfunc="sum").fillna(0)
    a.columns = ["buy" if c == "P" else "sell" for c in a.columns]
    for c in ("buy", "sell"):
        if c not in a:
            a[c] = 0.0
    ow = ow.groupby("ACCESSION_NUMBER").agg(owner=("RPTOWNERCIK", "first"), n_owners=("RPTOWNERCIK", "nunique"),
                                            rel=("RPTOWNER_RELATIONSHIP", lambda s: ",".join(sorted(set(",".join(s.dropna()).split(","))))),
                                            title=("RPTOWNER_TITLE", lambda s: " ".join(s.dropna())))
    m = sub.merge(a, left_on="ACCESSION_NUMBER", right_index=True).merge(ow, left_on="ACCESSION_NUMBER", right_index=True)
    m["d"] = pd.to_datetime(m.FILING_DATE, format="%d-%b-%Y")
    m["sym"] = m.ISSUERTRADINGSYMBOL.str.upper().str.strip()
    m["plan"] = m.AFF10B5ONE == "1"
    out.append(m[["sym", "d", "owner", "rel", "title", "buy", "sell", "plan"]])
    print(z.split("/")[-1], len(m), flush=True)
df = pd.concat(out).dropna(subset=["sym"])
df["officer"] = df.rel.str.contains("Officer", na=False)
df["director"] = df.rel.str.contains("Director", na=False)
df["tenpct"] = df.rel.str.contains("TenPercent", na=False)
df["chief"] = df.title.str.contains(r"\b(?:CEO|CFO|Chief Executive|Chief Financial|President)\b", case=False, na=False)
df.to_pickle(sys.argv[2])
print("rows", len(df), "buys", (df.buy > 0).sum(), "sells", (df.sell > 0).sum(), df.d.min().date(), df.d.max().date())
