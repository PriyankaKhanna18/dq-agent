"""Generate the synthetic KYC sample dataset, the 25 rules, golden specs and expected results.

Deterministic (seed 42). All people and identifiers are fictional.
Run from the dq_sample_data folder:  python scripts/generate_sample_data.py
"""
import csv, datetime as dt, json, random, re
from pathlib import Path
import pandas as pd

rng = random.Random(42)
TODAY = dt.date(2026, 10, 23)
ROOT = Path(__file__).resolve().parent.parent
NULL = r"\N"

REF_COUNTRIES = [("AE","United Arab Emirates"),("SA","Saudi Arabia"),("QA","Qatar"),("KW","Kuwait"),("BH","Bahrain"),
 ("OM","Oman"),("EG","Egypt"),("JO","Jordan"),("LB","Lebanon"),("IN","India"),("PK","Pakistan"),("BD","Bangladesh"),
 ("PH","Philippines"),("GB","United Kingdom"),("US","United States"),("CA","Canada"),("FR","France"),("DE","Germany"),
 ("IT","Italy"),("ES","Spain"),("CH","Switzerland"),("TR","Turkey"),("CN","China"),("SG","Singapore"),("MY","Malaysia"),
 ("NG","Nigeria"),("KE","Kenya"),("ZA","South Africa"),("AU","Australia"),("JP","Japan")]
CODES = [c for c, _ in REF_COUNTRIES]
GIVEN_EN = ["Mohammed","Fatima","Ahmed","Aisha","Omar","Layla","Khalid","Mariam","Yousef","Noura","Hassan","Sara","Ali","Huda","Saeed","Reem","Rashid","Amina","Tariq","Salma"]
GIVEN_AR = ["محمد","فاطمة","أحمد","عائشة","عمر","ليلى","خالد","مريم","يوسف","نورة","حسن","سارة","علي","هدى","سعيد","ريم","راشد","أمينة","طارق","سلمى"]
FAM_EN = ["Al Mansoori","Al Nahyan","Al Shamsi","Khan","Hussain","Al Ketbi","Rahman","Al Suwaidi","Sharma","Al Mazrouei"]
FAM_AR = ["المنصوري","النهيان","الشامسي","خان","حسين","الكتبي","رحمن","السويدي","شارما","المزروعي"]
ALLOWED_CCY = ["AED","USD","EUR","GBP","SAR"]
ACCT_TYPES = ["CURRENT","SAVINGS","FIXED_DEPOSIT"]

def rdate(a, b):
    return a + dt.timedelta(days=rng.randrange((b - a).days + 1))

def picker(n):
    pool = list(range(n)); rng.shuffle(pool)
    def pick(k):
        out = pool[:k]; del pool[:k]; return out
    return pick

# ---------------- customers ----------------
cust = []
for i in range(1, 1001):
    g, f = rng.randrange(20), rng.randrange(10)
    dob = rdate(dt.date(1945, 1, 1), dt.date(2005, 12, 31))
    rs = rng.randint(5, 95)
    rating = "LOW" if rs < 34 else "MEDIUM" if rs < 67 else "HIGH"
    kyc = "VERIFIED" if rng.random() < 0.88 else rng.choice(["PENDING", "EXPIRED"])
    if rating == "HIGH" and rng.random() < 0.85:
        kyc = "VERIFIED"
    res = "AE" if rng.random() < 0.85 else rng.choice(["SA","GB","IN","US","EG"])
    phone = f"+971{rng.randint(500000000, 599999999)}" if res == "AE" else f"+{rng.randint(10,99)}{rng.randint(100000000,999999999)}"
    cust.append(dict(
        customer_id=f"C{i:06d}", full_name_en=f"{GIVEN_EN[g]} {FAM_EN[f]}", full_name_ar=f"{GIVEN_AR[g]} {FAM_AR[f]}",
        date_of_birth=dob.isoformat(),
        nationality_code=rng.choice(CODES), residence_country=res,
        national_id=f"784-{dob.year}-{rng.randrange(10**7):07d}-{rng.randrange(10)}",
        email=f"{GIVEN_EN[g].lower()}.{FAM_EN[f].lower().replace(' ', '')}{i}@example.com", phone=phone,
        risk_score=rs, risk_rating=rating, onboarding_date=rdate(dt.date(2012,1,1), dt.date(2026,6,30)).isoformat(),
        kyc_status=kyc, kyc_review_date=rdate(dt.date(2024,1,1), dt.date(2026,10,1)).isoformat()))
C = pd.DataFrame(cust)
pk = picker(len(C))
for ix in pk(7): C.loc[ix, "full_name_en"] = "   "
for ix in pk(3): C.loc[ix, "full_name_en"] = None
for ix in pk(5): C.loc[ix, "full_name_en"] = C.loc[ix, "full_name_ar"]            # Arabic in the English field
for ix in pk(12): C.loc[ix, "full_name_ar"] = None
for ix in pk(6): C.loc[ix, "full_name_ar"] = C.loc[ix, "full_name_en"]            # Latin in the Arabic field
for ix in pk(5): C.loc[ix, "date_of_birth"] = None
for ix, v in zip(pk(8), ["TBD","31/12/1985","1990-02-30","unknown","1985-13-01","not provided","00/00/0000","1988-00-10"]):
    C.loc[ix, "date_of_birth"] = v
for ix, v in zip(pk(9), ["784-1990-123456-1","7841990123456781","784-19-1234567-1","ABC-1990-1234567-1","784-1990-1234567-12","784 1990 1234567 1","784-1990-12345A7-1","784-1990-1234567-","784-90-1234567-1"]):
    C.loc[ix, "national_id"] = v
for ix in pk(4): C.loc[ix, "national_id"] = None
dup_pairs = pk(12)
for a, b in zip(dup_pairs[:6], dup_pairs[6:]):
    C.loc[a, "national_id"] = C.loc[b, "national_id"]                              # 6 shared national IDs
for ix, v in zip(pk(8), ["john.doe@","no-at-sign.com","a@b","@example.com","jane doe@example.com","user@@example.com","user@example","user@.com"]):
    C.loc[ix, "email"] = v
ae_rows = [i for i in range(len(C)) if C.loc[i, "residence_country"] == "AE"]
rng.shuffle(ae_rows)
for ix, v in zip(ae_rows[:10], ["0501234567","+97150123","+971-50-123-4567","+971 50 123 4567","971501234567","+9715012345678","+971abc123456","00971501234567","+971501234","+97150-1234567"]):
    C.loc[ix, "phone"] = v
for ix, v in zip(pk(6), ["XX","UAE","ZZ","99","USA","Uk"]): C.loc[ix, "nationality_code"] = v
for ix, v in zip(pk(6), [-5,-1,101,120,250,999]): C.loc[ix, "risk_score"] = v
for ix, v in zip(pk(7), ["2005-03-14","2008-11-02","2001-06-30","2009-12-31","2026-12-01","2027-02-15","2026-11-20"]): C.loc[ix, "onboarding_date"] = v
for ix, v in zip(pk(7), ["TBD","2025-13-45","31/12/2025","2025-02-30","pending","N/A","2024-00-15"]): C.loc[ix, "kyc_review_date"] = v
dups = C.sample(5, random_state=7)
C = pd.concat([C, dups], ignore_index=True)                                          # 5 duplicate customer IDs

# ---------------- accounts ----------------
name_by_id = {c["customer_id"]: c["full_name_en"] for c in cust}
acc = []
true_open = {}
for i in range(1, 1501):
    cid = f"C{rng.randint(1,1000):06d}"
    t = rng.choice(ACCT_TYPES)
    op = rdate(dt.date(2010,1,1), dt.date(2026,9,30))
    aid = f"AC{10000000 + i}"
    true_open[aid] = op
    acc.append(dict(account_id=aid, customer_id=cid, account_type=t,
                    currency=rng.choices(ALLOWED_CCY, [50,25,10,8,7])[0], opening_date=op.isoformat(),
                    status=rng.choices(["ACTIVE","DORMANT","CLOSED"], [80,12,8])[0],
                    branch_code=str(rng.randint(1001, 1040)), account_title=f"{name_by_id[cid]} - {t}"))
A = pd.DataFrame(acc)
pa = picker(len(A))
for ix in pa(9): A.loc[ix, "currency"] = None
for ix, v in zip(pa(6), ["XXX","DOLLAR","USD ","aed","Dirham","US"]): A.loc[ix, "currency"] = v
for ix, v in zip(pa(5), ["2026-11-15","2027-01-10","2026-12-31","2028-05-05","2026-10-30"]): A.loc[ix, "opening_date"] = v
for ix, v in zip(pa(3), ["1998-03-01","1999-07-19","1997-12-12"]): A.loc[ix, "opening_date"] = v
for ix, v in zip(pa(8), ["BR-12","ABC","--","N/A","B1002","12-34","x","ten"]): A.loc[ix, "branch_code"] = v
for ix in pa(5):
    A.loc[ix, "account_title"] = "حساب " + cust[rng.randrange(1000)]["full_name_ar"]
for ix, v in zip(pa(7), ["AC123","ac12345678","AC1234567X","AC-12345678","AC123456789","A12345678","AC1234567"]):
    A.loc[ix, "account_id"] = v

# ---------------- transactions ----------------
tx = []
for i in range(1, 5001):
    ai = rng.randrange(len(A))
    aid_final, aid_orig = A.loc[ai, "account_id"], f"AC{10000000 + ai + 1}"
    op = true_open[aid_orig]
    d = op + dt.timedelta(days=rng.randrange(0, 900))
    if d > TODAY: d = rdate(op, TODAY) if op < TODAY else TODAY
    amt = round(min(max(rng.lognormvariate(6, 1.2), 5), 400000), 2)
    ccy = A.loc[ai, "currency"] if A.loc[ai, "currency"] in ALLOWED_CCY else "AED"
    cp = None if rng.random() < 0.35 else rng.choice(CODES)
    tx.append(dict(txn_id=f"T{100000000 + i}", account_id=aid_final, txn_date=d.isoformat(), amount=amt, currency=ccy,
                   channel=rng.choice(["ATM","ONLINE","BRANCH","POS","WIRE"]), txn_type=rng.choice(["DEBIT","CREDIT"]),
                   counterparty_country=cp))
T = pd.DataFrame(tx)
pt = picker(len(T))
for ix in pt(11): T.loc[ix, "amount"] = None
for ix, v in zip(pt(9), [0, -10, -250.5, 0, -1, -9999, -75.25, 0, -3]): T.loc[ix, "amount"] = v
for ix, v in zip(pt(5), [5000001, 7500000, 12000000, 6000000, 9999999]): T.loc[ix, "amount"] = v
nn = [i for i in range(len(T)) if T.loc[i, "counterparty_country"] is not None]
rng.shuffle(nn)
for ix, v in zip(nn[:8], ["XX","UAE","ZZ","99","USA","Uk","UNKNOWN","AEE"]): T.loc[ix, "counterparty_country"] = v
open_final = dict(zip(A["account_id"], pd.to_datetime(A["opening_date"])))
pre = picker(len(T))
for ix in pre(15):
    od = open_final[T.loc[ix, "account_id"]].date()
    T.loc[ix, "txn_date"] = (od - dt.timedelta(days=rng.randint(1, 400))).isoformat()
T = pd.concat([T, T.sample(6, random_state=11)], ignore_index=True)                  # 6 duplicate txn IDs

R = pd.DataFrame(REF_COUNTRIES, columns=["country_code", "country_name"])

# ---------------- rules, golden specs, ground truth ----------------
def blank(s): return s.isna() | (s.astype("string").str.strip() == "")
def vdate(v):
    try: dt.datetime.strptime(v, "%Y-%m-%d"); return True
    except Exception: return False
def vint(v):
    try: int(v); return True
    except Exception: return False
NA = r"[؀-ۿ]"

EMAIL = r"^[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}$"
RULES = [
 ("R01","Every customer must have an English full name recorded.","no_data","customers",["full_name_en"],[],{"treat_blank_as_null":True}),
 ("R02","Date of birth must be provided for every customer.","no_data","customers",["date_of_birth"],[],{"treat_blank_as_null":True}),
 ("R03","Every account must have a currency.","no_data","accounts",["currency"],[],{"treat_blank_as_null":True}),
 ("R04","Every transaction must have an amount.","no_data","transactions",["amount"],[],{"treat_blank_as_null":True}),
 ("R05","Transaction amounts must be greater than zero and not exceed 5,000,000.","range","transactions",["amount"],[],{"min":0.01,"max":5000000}),
 ("R06","Customer onboarding dates must fall between January 1, 2010 and today.","range","customers",["onboarding_date"],[],{"min":"2010-01-01","max":"2026-10-23"}),
 ("R07","Account opening dates must fall between January 1, 2000 and today.","range","accounts",["opening_date"],[],{"min":"2000-01-01","max":"2026-10-23"}),
 ("R08","Customer risk scores must be between 0 and 100.","range","customers",["risk_score"],[],{"min":0,"max":100}),
 ("R09","Customer IDs must be unique.","duplicate","customers",["customer_id"],[],{"key_columns":["customer_id"]}),
 ("R10","No two customers may share the same national ID.","duplicate","customers",["national_id"],[{"column":"national_id","op":"is_not_null","value":None}],{"key_columns":["national_id"]}),
 ("R11","Transaction IDs must be unique.","duplicate","transactions",["txn_id"],[],{"key_columns":["txn_id"]}),
 ("R12","Customer nationality must be a valid country code from the country reference list.","reference_data","customers",["nationality_code"],[],{"reference_table":"ref_countries","reference_column":"country_code"}),
 ("R13","Account currency must be one of AED, USD, EUR, GBP or SAR.","reference_data","accounts",["currency"],[],{"allowed_values":ALLOWED_CCY}),
 ("R14","A transaction must not be dated before the opening date of its account.",None,"transactions",["txn_date"],[],None),
 ("R15","Counterparty country, when provided, must be a valid country code from the country reference list.","reference_data","transactions",["counterparty_country"],[{"column":"counterparty_country","op":"is_not_null","value":None}],{"reference_table":"ref_countries","reference_column":"country_code"}),
 ("R16","Customer date of birth must be a valid date.","data_type","customers",["date_of_birth"],[],{"expected_type":"DATE"}),
 ("R17","Account branch code must be numeric.","data_type","accounts",["branch_code"],[],{"expected_type":"INT64"}),
 ("R18","KYC review date must be a valid date.","data_type","customers",["kyc_review_date"],[],{"expected_type":"DATE"}),
 ("R19","National ID must follow the format 784-YYYY-NNNNNNN-C.","pattern","customers",["national_id"],[],{"regex":r"^784-[0-9]{4}-[0-9]{7}-[0-9]$"}),
 ("R20","Customer email addresses must be in a valid format.","pattern","customers",["email"],[],{"regex":EMAIL}),
 ("R21","Phone numbers of customers resident in the UAE must be in the format +971 followed by nine digits.","pattern","customers",["phone"],[{"column":"residence_country","op":"=","value":"AE"}],{"regex":r"^\+971[0-9]{9}$"}),
 ("R22","Account IDs must be the letters AC followed by eight digits.","pattern","accounts",["account_id"],[],{"regex":r"^AC[0-9]{8}$"}),
 ("R23","Arabic names must be written in Arabic script.","language","customers",["full_name_ar"],[{"column":"full_name_ar","op":"is_not_null","value":None}],{"expected_script":"Arabic"}),
 ("R24","English names must be written in Latin script.","language","customers",["full_name_en"],[{"column":"full_name_en","op":"is_not_null","value":None}],{"expected_script":"Latin"}),
 ("R25","Customers rated high risk must have a verified KYC status.",None,"customers",["risk_rating","kyc_status"],[],None),
]
DF = {"customers": C, "accounts": A, "transactions": T}
def truth(rid, df):
    n = len(df)
    if rid == "R01": f = blank(df.full_name_en).sum(); return n, int(f), 0
    if rid == "R02": f = blank(df.date_of_birth).sum(); return n, int(f), 0
    if rid == "R03": return n, int(blank(df.currency).sum()), 0
    if rid == "R04": return n, int(blank(df.amount).sum()), 0
    if rid == "R05": s = df.amount.dropna().astype(float); return n, int(((s < 0.01) | (s > 5e6)).sum()), 0
    if rid == "R06": s = df.onboarding_date; return n, int(((s < "2010-01-01") | (s > "2026-10-23")).sum()), 0
    if rid == "R07": s = df.opening_date; return n, int(((s < "2000-01-01") | (s > "2026-10-23")).sum()), 0
    if rid == "R08": s = df.risk_score.dropna().astype(float); return n, int(((s < 0) | (s > 100)).sum()), 0
    if rid == "R09": return n, int(df.customer_id.duplicated().sum()), 0
    if rid == "R10": d = df[df.national_id.notna()]; return len(d), int(d.national_id.duplicated().sum()), n - len(d)
    if rid == "R11": return n, int(df.txn_id.duplicated().sum()), 0
    if rid == "R12": s = df.nationality_code.dropna(); return n, int((~s.isin(CODES)).sum()), 0
    if rid == "R13": s = df.currency.dropna(); return n, int((~s.isin(ALLOWED_CCY)).sum()), 0
    if rid == "R14":
        m = df.merge(A[["account_id", "opening_date"]].drop_duplicates("account_id"), on="account_id", how="left", suffixes=("", "_a"))
        return n, int((m.txn_date < m.opening_date).sum()), 0
    if rid == "R15": d = df[df.counterparty_country.notna()]; return len(d), int((~d.counterparty_country.isin(CODES)).sum()), n - len(d)
    if rid == "R16": s = df.date_of_birth.dropna(); return n, int((~s.map(vdate)).sum()), 0
    if rid == "R17": s = df.branch_code.dropna(); return n, int((~s.map(vint)).sum()), 0
    if rid == "R18": s = df.kyc_review_date.dropna(); return n, int((~s.map(vdate)).sum()), 0
    if rid == "R19": s = df.national_id.dropna(); return n, int((~s.str.contains(r"^784-[0-9]{4}-[0-9]{7}-[0-9]$", regex=True)).sum()), 0
    if rid == "R20": s = df.email.dropna(); return n, int((~s.str.contains(EMAIL, regex=True)).sum()), 0
    if rid == "R21": d = df[df.residence_country == "AE"]; s = d.phone.dropna(); return len(d), int((~s.str.contains(r"^\+971[0-9]{9}$", regex=True)).sum()), n - len(d)
    if rid == "R22": s = df.account_id.dropna(); return n, int((~s.str.contains(r"^AC[0-9]{8}$", regex=True)).sum()), 0
    if rid == "R23": d = df[df.full_name_ar.notna()]; return len(d), int(d.full_name_ar.str.contains(r"[A-Za-z]", regex=True).sum()), n - len(d)
    if rid == "R24": d = df[df.full_name_en.notna()]; return len(d), int(d.full_name_en.str.contains(NA, regex=True).sum()), n - len(d)
    if rid == "R25": return n, int(((df.risk_rating == "HIGH") & (df.kyc_status != "VERIFIED")).sum()), 0

owners = {"customers": "Customer Data Steward", "accounts": "Account Operations", "transactions": "Financial Crime Compliance"}
golden, expected, rules_out = [], [], []
for rid, text, dim, table, cols, flt, params in RULES:
    ev, fl, ex = truth(rid, DF[table])
    expected.append(dict(rule_id=rid, evaluated=ev, failing=fl, excluded_by_filter=ex))
    rules_out.append(dict(rule_id=rid, text=text))
    if dim:
        golden.append(dict(rule_id=rid, fits_template=True, dimension=dim, table=table, columns=cols, filter=flt, parameters=params,
                           severity="high" if dim in ("no_data","duplicate","reference_data") else "medium", owner=owners[table], description=text))
    else:
        golden.append(dict(rule_id=rid, fits_template=False, table=table, columns=cols,
                           note="Long-tail rule (cross-table or conditional). Not expected to compile from templates; handled by the Stage 2 fallback path."))

# ---------------- write files ----------------
def write(df, name):
    df.to_csv(ROOT / "data" / f"{name}.csv", index=False, na_rep=NULL, quoting=csv.QUOTE_MINIMAL)
write(C, "customers"); write(A, "accounts"); write(T, "transactions"); write(R, "ref_countries")
pd.DataFrame(rules_out).to_csv(ROOT / "data" / "rules_25.csv", index=False)
(ROOT / "evals" / "golden_specs.json").write_text(json.dumps(golden, indent=2, ensure_ascii=False), encoding="utf-8")
pd.DataFrame(expected).to_csv(ROOT / "evals" / "expected_results.csv", index=False)
print({k: len(v) for k, v in {"customers": C, "accounts": A, "transactions": T, "ref_countries": R}.items()})
print(pd.DataFrame(expected).to_string(index=False))
print("template fit:", sum(g["fits_template"] for g in golden), "of", len(golden))
