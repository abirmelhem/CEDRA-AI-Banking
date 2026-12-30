"""Serve learned model coefficients in Python, not in the browser."""
from __future__ import annotations
from dataclasses import dataclass
from pathlib import Path
import json, math, re
from collections import Counter

ARTIFACTS=Path(__file__).resolve().parents[1]/"artifacts"
FEATURE_LABELS=("Amount relative to usual spending","Unrecognized device","Unusual location","Recent transaction attempts","Late-night activity")

@dataclass(frozen=True)
class RiskResult:
    probability: float
    risk: int
    flagged: bool
    reasons: list[dict]
    features: list[float]

class ModelService:
    def __init__(self):
        self.fraud=json.loads((ARTIFACTS/"fraud_model.json").read_text())
        self.category=json.loads((ARTIFACTS/"category_model.json").read_text())

    def classify_risk(self, amount: float, currency: str, new_device=False,
                      foreign_location=False,recent_attempts=0,late_night=False) -> RiskResult:
        # Fixed synthetic customer baseline; not a model of a real individual.
        baseline=30 if currency=="USD" else 2_700_000
        features=[math.log1p(amount/baseline),float(new_device),float(foreign_location),float(recent_attempts),float(late_night)]
        contributions=[x*w for x,w in zip(features,self.fraud["coef"])]
        z=self.fraud["intercept"]+sum(contributions)
        probability=1/(1+math.exp(-z))
        risk=math.floor(probability*100)
        reasons=sorted(
            [{"name":name,"weight":round(value,6)} for name,value in zip(FEATURE_LABELS,contributions) if abs(value)>.04],
            key=lambda x:abs(x["weight"]),reverse=True)
        return RiskResult(probability,risk,probability>=self.fraud["threshold"],reasons,features)

    def merchant_category(self,name:str)->str:
        model=self.category
        indices=Counter(model["vocabulary"][t] for t in re.findall(r"[a-z0-9]{2,}",name.lower()) if t in model["vocabulary"])
        if not indices:return "Other"
        scores=[prior+sum(count*weights[idx] for idx,count in indices.items()) for prior,weights in zip(model["log_prior"],model["log_prob"])]
        return model["classes"][max(range(len(scores)),key=scores.__getitem__)]

    def public_metadata(self):
        return {**{k:v for k,v in self.fraud.items() if k not in ("coef","intercept")},
                "coefficients":[{"feature":n,"weight":v} for n,v in zip(self.fraud["features"],self.fraud["coef"])],
                "category":{"name":self.category["name"],"training_samples":self.category["training_samples"],"evaluation":self.category["evaluation"]}}
