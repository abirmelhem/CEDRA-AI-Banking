import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from concurrent.futures import ThreadPoolExecutor
from fastapi.testclient import TestClient
from backend.main import create_app

class BankingTests(unittest.TestCase):
    def setUp(self):
        self.tmp=TemporaryDirectory()
        self.app=create_app(Path(self.tmp.name)/"test.sqlite")
        self.client=TestClient(self.app)

    def tearDown(self):
        self.client.close()
        self.tmp.cleanup()

    def state(self):return self.client.get("/api/state").json()
    def payload(self, key="normal-0001",**extra):
        return {"request_id":key,"kind":"transfer","name":"Demo recipient","amount":"50.00","currency":"USD",**extra}
    def post(self,key="normal-0001",**extra):
        return self.client.post("/api/transactions",json=self.payload(key,**extra))
    def suspicious(self,key="highrisk-01",**extra):
        fields={"kind":"card","name":"International electronics store","amount":"180","new_device":True,
                "foreign_location":True,"recent_attempts":5,"late_night":True}
        return self.post(key,**{**fields,**extra})

    def test_initial_seed_balances(self):
        self.assertEqual(self.state()["balances"],{"USD":247.5,"LBP":450000,"SAV":40})
        self.assertEqual(len(self.state()["transactions"]),9)

    def test_transfer_posts_two_balanced_entries(self):
        response=self.post();self.assertEqual(response.status_code,201)
        tx=response.json()["transaction"]
        self.assertEqual(tx["status"],"Completed")
        self.assertEqual(self.state()["balances"]["USD"],197.5)
        self.assertEqual(self.state()["recipient"]["USD"],125)
        with self.app.state.banking.db.transaction() as db:
            row=db.execute("SELECT COUNT(*), SUM(change_minor) FROM ledger_entries WHERE transaction_id=?",(tx["id"],)).fetchone()
            self.assertEqual(tuple(row),(2,0))

    def test_duplicate_request_is_idempotent(self):
        first=self.post().json();second=self.post().json()
        self.assertTrue(second["replayed"]);self.assertEqual(first["transaction"]["id"],second["transaction"]["id"])
        self.assertEqual(self.state()["balances"]["USD"],197.5)
        self.assertEqual(self.post(amount="60").status_code,409)

    def test_risk_hold_and_reject_never_debit(self):
        tx=self.suspicious().json()["transaction"]
        self.assertTrue(tx["flagged"]);self.assertEqual(tx["status"],"Pending")
        self.assertEqual(self.state()["balances"]["USD"],247.5)
        r=self.client.post(f"/api/transactions/{tx['id']}/review",json={"decision":"reject"})
        self.assertEqual(r.status_code,200);self.assertEqual(r.json()["balances"]["USD"],247.5)
        self.assertEqual(r.json()["transactions"][0]["status"],"Rejected")
        self.assertEqual(self.client.post(f"/api/transactions/{tx['id']}/review",json={"decision":"approve"}).status_code,409)

    def test_approve_once_posts_balance(self):
        tx=self.suspicious().json()["transaction"]
        r=self.client.post(f"/api/transactions/{tx['id']}/review",json={"decision":"approve"})
        self.assertEqual(r.status_code,200)
        self.assertEqual(r.json()["balances"]["USD"],67.5)
        self.assertEqual(self.client.post(f"/api/transactions/{tx['id']}/review",json={"decision":"approve"}).status_code,409)

    def test_pending_funds_are_rechecked_on_approval(self):
        tid=self.suspicious().json()["transaction"]["id"]
        self.assertEqual(self.post(amount="100").status_code,201)
        r=self.client.post(f"/api/transactions/{tid}/review",json={"decision":"approve"})
        self.assertEqual(r.status_code,409)
        self.assertEqual(self.state()["balances"]["USD"],147.5)

    def test_frozen_card_and_unfreeze(self):
        self.assertEqual(self.client.post("/api/card/freeze",json={"frozen":True}).status_code,200)
        r=self.post(kind="card",name="Coffee House",amount="12.50")
        self.assertEqual(r.status_code,409)
        self.client.post("/api/card/freeze",json={"frozen":False})
        tx=self.post(kind="card",name="Coffee House",amount="12.50").json()["transaction"]
        self.assertEqual(tx["category"],"Dining");self.assertEqual(tx["status"],"Completed")

    def test_validation_and_overdraft(self):
        for v in ["0","-1","1.001","NaN"]:
            self.assertEqual(self.post(amount=v).status_code,422,v)
        self.assertEqual(self.post(currency="EUR").status_code,422)
        self.assertEqual(self.post(amount="300").status_code,409)
        self.assertEqual(self.post(currency="LBP",amount="1.5").status_code,422)
        self.assertEqual(self.post(recent_attempts=9).status_code,422)

    def test_lbp_units_and_both_account_updates(self):
        r=self.post(currency="LBP",amount="50000")
        self.assertEqual(r.status_code,201)
        self.assertEqual(r.json()["state"]["balances"]["LBP"],400000)
        self.assertEqual(r.json()["state"]["recipient"]["LBP"],300000)

    def test_concurrent_debits_cannot_overdraw(self):
        def pay(i):
            # Two accepted by balance check if concurrent writes were not serialized.
            return self.post(key=f"parallel-{i}",kind="transfer",amount="150").status_code
        with ThreadPoolExecutor(max_workers=2) as pool:results=list(pool.map(pay,[1,2]))
        self.assertCountEqual(results,[201,409])
        self.assertEqual(self.state()["balances"]["USD"],97.5)

    def test_audit_reset_and_read_only_state(self):
        self.post()
        audit=self.client.get("/api/audit").json()
        self.assertEqual(audit[0]["action"],"TRANSACTION_SCREENED")
        self.assertEqual(self.client.post("/api/state",json={"balances":{"USD":1000000}}).status_code,405)
        reset=self.client.post("/api/reset",json={"confirm":"RESET_DEMO"})
        self.assertEqual(reset.status_code,200);self.assertEqual(reset.json()["balances"]["USD"],247.5)

    def test_metadata_and_assets(self):
        m=self.client.get("/api/models").json()
        self.assertEqual(len(m["comparison"]),3)
        self.assertEqual(sum(sum(row) for row in m["metrics"]["confusion_matrix"]),m["test_samples"])
        self.assertEqual(self.client.get("/").status_code,200)
        self.assertEqual(self.client.get("/assets/js/app.js").status_code,200)
        self.assertEqual(self.client.get("/docs").status_code,200)

if __name__=="__main__":unittest.main()
