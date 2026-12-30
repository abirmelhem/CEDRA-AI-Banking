"""Domain service: server-side ledger, fraud screening, idempotency and review."""
from __future__ import annotations
import json, hashlib, uuid
from datetime import datetime,timezone,timedelta
from decimal import Decimal
from backend.database import Database,balance,bump_revision
from backend.inference import ModelService
from backend.models import TransactionRequest

def now():
    return datetime.now(timezone.utc).isoformat()

def as_minor(amount:Decimal,currency:str)->int:
    factor=100 if currency=="USD" else 1
    units=amount*factor
    if units!=units.to_integral_value():
        raise DomainError(422,"USD supports two decimal places; LBP uses whole lira.")
    return int(units)

def as_amount(amount:int,currency:str):
    return amount/100 if currency=="USD" else amount

class DomainError(Exception):
    def __init__(self,status,message):
        self.status=status
        self.message=message
        super().__init__(message)

class BankingService:
    def __init__(self,db:Database,models:ModelService):
        self.db,self.models=db,models
        with db.transaction(write=True) as con:
            if not con.execute("SELECT 1 FROM accounts LIMIT 1").fetchone():
                self._seed(con)

    def _audit(self,con,action,target,details):
        con.execute("INSERT INTO audit_events(occurred_at,action,target,details) VALUES (?,?,?,?)",(now(),action,target,json.dumps(details)))

    def _post_ledger(self,con,tid,source,destination,amount):
        if source==destination:raise DomainError(422,"Accounts must differ.")
        con.executemany("INSERT INTO ledger_entries(transaction_id,account_id,change_minor) VALUES (?,?,?)",
                        [(tid,source,-amount),(tid,destination,amount)])
        assert con.execute("SELECT SUM(change_minor) FROM ledger_entries WHERE transaction_id=?",(tid,)).fetchone()[0]==0

    def _insert(self,con,*,tid,key,request_hash,date,kind,merchant,currency,amount,source,dest,category,status,result,input_data):
        con.execute("""INSERT INTO transactions(id,request_id,request_hash,created_at,kind,merchant,currency,amount_minor,source_id,destination_id,
            category,status,probability,risk,flagged,model_version,explanation,input_json)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            (tid,key,request_hash,date,kind,merchant,currency,amount,source,dest,category,status,result.probability,result.risk,int(result.flagged),
             self.models.fraud["version"],json.dumps(result.reasons),json.dumps(input_data)))

    def _seed(self,con):
        samples=[
            ("Freelance payment",26000,"Income","income",1),
            ("Spinneys",3250,"Groceries","card",2),("Connex",1000,"Transport","card",3),
            ("Coffee House",450,"Dining","card",3),("University print shop",650,"Education","card",4),
            ("Local Bookshop",875,"Shopping","card",5),("Touch recharge",800,"Other","card",5),
            ("Local market",1975,"Groceries","card",6),("Taxi",600,"Transport","card",7),
        ]
        net=sum(amount if kind=="income" else -amount for _,amount,_,kind,_ in samples)
        con.executemany("INSERT INTO accounts VALUES (?,?,?,?)",[
            ("customer-USD","Demo customer","USD",24750-net),
            ("customer-LBP","Demo customer","LBP",450000),
            ("savings-USD","Demo savings","USD",4000),
            ("recipient-USD","Demo recipient","USD",7500),
            ("recipient-LBP","Demo recipient","LBP",250000),
            ("clearing-USD","External demo clearing","USD",10000000),
            ("clearing-LBP","External demo clearing","LBP",1000000000),
        ])
        con.execute("INSERT INTO cards VALUES('demo-card','customer-USD',0)")
        for i,(name,amount,category,kind,days) in enumerate(samples):
            source,dest=("clearing-USD","customer-USD") if kind=="income" else ("customer-USD","clearing-USD")
            date=(datetime.now(timezone.utc)-timedelta(days=days)).isoformat()
            result=self.models.classify_risk(as_amount(amount,"USD"),"USD")
            tid=f"CD-204{i}"
            self._insert(con,tid=tid,key=f"seed-{i:04d}",request_hash="seed",date=date,kind=kind,merchant=name,currency="USD",amount=amount,source=source,dest=dest,category=category,status="Completed",result=result,input_data={"seed":True})
            self._post_ledger(con,tid,source,dest,amount)
        self._audit(con,"DEMO_INITIALIZED","sandbox",{})
        bump_revision(con)

    def _tx(self,row):
        return {"id":row["id"],"name":row["merchant"],"amount":as_amount(row["amount_minor"],row["currency"]),"currency":row["currency"],
                "type":row["kind"],"category":row["category"],"status":row["status"],"date":row["created_at"],"risk":row["risk"],
                "flagged":bool(row["flagged"]),"probability":row["probability"],"reasons":json.loads(row["explanation"]),
                "modelVersion":row["model_version"],"data":json.loads(row["input_json"]),"reviewedAt":row["reviewed_at"]}

    def _snapshot(self,con):
        return {"revision":con.execute("SELECT value FROM metadata WHERE key='revision'").fetchone()[0],
                "balances":{"USD":as_amount(balance(con,"customer-USD"),"USD"),"LBP":balance(con,"customer-LBP"),"SAV":as_amount(balance(con,"savings-USD"),"USD")},
                "recipient":{"USD":as_amount(balance(con,"recipient-USD"),"USD"),"LBP":balance(con,"recipient-LBP")},
                "frozen":bool(con.execute("SELECT frozen FROM cards WHERE id='demo-card'").fetchone()[0]),
                "transactions":[self._tx(row) for row in con.execute("SELECT * FROM transactions ORDER BY created_at DESC,id DESC")],
                "threshold":self.models.fraud["threshold"]}

    def snapshot(self):
        with self.db.transaction() as con:return self._snapshot(con)

    def submit(self,request:TransactionRequest):
        amount=as_minor(request.amount,request.currency)
        payload=request.model_dump(mode="json")
        fingerprint=hashlib.sha256(json.dumps(payload,sort_keys=True).encode()).hexdigest()
        source=f"customer-{request.currency}"
        destination=f"recipient-{request.currency}" if request.kind=="transfer" else f"clearing-{request.currency}"
        with self.db.transaction(write=True) as con:
            prior=con.execute("SELECT * FROM transactions WHERE request_id=?",(request.request_id,)).fetchone()
            if prior:
                if prior["request_hash"]!=fingerprint:raise DomainError(409,"Request identifier was reused with a different payment.")
                return {"transaction":self._tx(prior),"state":self._snapshot(con),"replayed":True}
            if request.kind=="card" and con.execute("SELECT frozen FROM cards WHERE id='demo-card'").fetchone()[0]:
                raise DomainError(409,"Card is frozen. Unfreeze it before paying.")
            if balance(con,source)<amount:raise DomainError(409,"Insufficient simulated funds.")
            result=self.models.classify_risk(as_amount(amount,request.currency),request.currency,request.new_device,request.foreign_location,request.recent_attempts,request.late_night)
            status="Pending" if result.flagged else "Completed"
            tid="CD-"+uuid.uuid4().hex[:10].upper()
            category="Transfer" if request.kind=="transfer" else self.models.merchant_category(request.name)
            self._insert(con,tid=tid,key=request.request_id,request_hash=fingerprint,date=now(),kind=request.kind,merchant=request.name,
                         currency=request.currency,amount=amount,source=source,dest=destination,category=category,status=status,result=result,
                         input_data={**payload,"feature_vector":result.features})
            if status=="Completed":self._post_ledger(con,tid,source,destination,amount)
            self._audit(con,"TRANSACTION_SCREENED",tid,{"status":status,"risk":result.risk,"model":self.models.fraud["version"]})
            bump_revision(con)
            tx=con.execute("SELECT * FROM transactions WHERE id=?",(tid,)).fetchone()
            return {"transaction":self._tx(tx),"state":self._snapshot(con),"replayed":False}

    def review(self,tid,decision):
        with self.db.transaction(write=True) as con:
            row=con.execute("SELECT * FROM transactions WHERE id=?",(tid,)).fetchone()
            if not row:raise DomainError(404,"Transaction not found.")
            if row["status"]!="Pending":raise DomainError(409,"Only pending payments can be reviewed.")
            if decision=="approve":
                if row["kind"]=="card" and con.execute("SELECT frozen FROM cards WHERE id='demo-card'").fetchone()[0]:
                    raise DomainError(409,"Card is frozen.")
                if balance(con,row["source_id"])<row["amount_minor"]:
                    raise DomainError(409,"Insufficient funds to approve this payment.")
                self._post_ledger(con,tid,row["source_id"],row["destination_id"],row["amount_minor"])
            status="Completed" if decision=="approve" else "Rejected"
            con.execute("UPDATE transactions SET status=?,reviewed_at=? WHERE id=?",(status,now(),tid))
            self._audit(con,"REVIEW_"+decision.upper(),tid,{"status":status})
            bump_revision(con)
            return self._snapshot(con)

    def freeze(self,frozen):
        with self.db.transaction(write=True) as con:
            con.execute("UPDATE cards SET frozen=? WHERE id='demo-card'",(int(frozen),))
            self._audit(con,"CARD_FROZEN" if frozen else "CARD_UNFROZEN","demo-card",{})
            bump_revision(con)
            return self._snapshot(con)

    def reset(self):
        with self.db.transaction(write=True) as con:
            for table in ("ledger_entries","transactions","cards","accounts","audit_events"):
                con.execute(f"DELETE FROM {table}") # fixed internal table names
            self._seed(con)
            return self._snapshot(con)

    def audit(self):
        with self.db.transaction() as con:
            return [{"id":r["id"],"time":r["occurred_at"],"action":r["action"],"target":r["target"],"details":json.loads(r["details"])}
                    for r in con.execute("SELECT * FROM audit_events ORDER BY id DESC LIMIT 100")]
