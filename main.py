from datetime import datetime
from collections import defaultdict
import string
import json

#system a
with open("input_a.json","r") as f:
    system_a = json.load(f)

#system b
with open("input_b.json","r") as f:
    system_b = json.load(f)

#merchant_mapping
with open("merchant_map.json","r") as f:
    merchant_mapping = json.load(f)


#CONFIGURATION
AMOUNT_TOLERENCE = 0.50
TIME_TOLERANCE_SECOND =120

#NORMAlLIZATION THE MERCHANT NAMES
def normalize_merchant_name(name,mapping):
    name= name.lower()
    translator = str.maketrans('', '', 'string.punctuation')
    name = name.translate(translator)

    name=name.replace(" ","")

    if name in mapping:
        return mapping[name]
    return name

def parse_timestamp(ts):
    ts=ts.strip()
    
    dt=datetime.strptime(ts,"%Y-%m-%d %H:%M:%S %z")

    return dt.timestamp()

#MATCHING UTILITIES
def merchant_match(txn_a,txn_b):
    return txn_a["merchant_norm"] == txn_b["merchant_norm"]

def amount_match(txn_a,txn_b):
    return abs(txn_a["amount"] - txn_b["amount"]) <= AMOUNT_TOLERENCE   #0.20<=0.50

def timestamp_match(txn_a,txn_b):     #10:00:00  10:01:10   = 70 sec < 120 sec
    return abs(txn_a["ts"] - txn_b["ts"]) <= TIME_TOLERANCE_SECOND

def valid_match(txn_a,txn_b):
    return merchant_match(txn_a,txn_b) and amount_match(txn_a,txn_b) and timestamp_match(txn_a,txn_b)


#PREPROESSING
def preprocess(transactions,mapping):
    results = []
    for txn in transactions:
        txn_copy = txn.copy()
        txn_copy["merchant_norm"] = normalize_merchant_name(txn_copy["merchant"],mapping)
        txn_copy["ts"]= parse_timestamp(txn["ts"])
        results.append(txn_copy)
    return results


#BUILD CANDIDATES
def build_candidates_pairs(system_a,system_b):
    candidates = []
    for a in system_a:
        for b in system_b:
            if valid_match(a,b):
                candidates.append((
                    abs(a["ts"]-b["ts"]),
                    a,b))
    return candidates


def perform_matching(system_a,system_b):
    candidates = build_candidates_pairs(system_a,system_b)
    candidates.sort(key=lambda x: x[0])
    matched_a=set()
    matched_b=set()
    matches=[]   # 50 10 30     10 30 50

    for time_diff,a,b in candidates:
        if a["id"] in matched_a:
            continue
        if b["id"] in matched_b:
            continue    

        matched_a.add(a["id"])
        matched_b.add(b["id"])

        matches.append(
        {
            "A_transaction":a["id"],
            "B_transaction":b["id"],
            "time_difference_seconds":round(time_diff,2),
            "amount_difference":round(
                abs(a["amount"]-b["amount"]),
                2
            )
        }
    )
        
    return matches,matched_a,matched_b


def reason_for_unmatched(txn,opposite_side):
    merchant_found = False
    amount_found = False

    for other in opposite_side:
        if txn["merchant_norm"] == other["merchant_norm"]:
            merchant_found = True
            if amount_match(txn,other):
                amount_found = True
                
                if timestamp_match(txn,other):
                    return "Unexpected unmatched case"

    if not merchant_found:
        return "No merchant match"
    if not amount_found:
        return "No amount match"
    return "No timestamp match"
    


def reconcile(system_a,system_b,merchant_mapping):
    system_a = preprocess(system_a,merchant_mapping)
    system_b = preprocess(system_b,merchant_mapping)

    matches,matched_a,matched_b=perform_matching(system_a,system_b)

    unmatched_a=[]

    for txn in system_a:
        if txn in system_a:
            if txn["id"] not in matched_a:
                unmatched_a.append(
                    {
                        "id":txn["id"],
                        "reason":reason_for_unmatched(txn,system_b)
                    }
                )

    unmatched_b=[]

    for txn in system_b:
        if txn in system_b:
            if txn["id"] not in matched_b:
                unmatched_b.append(
                    {
                        "id":txn["id"],
                        "reason":reason_for_unmatched(txn,system_a)
                    }
                )

    summary={
        "total_A":len(system_a),
        "total_B":len(system_b),
        "matched_count":len(matches),
        "unmatched_A_count":len(unmatched_a),
        "unmatched_B_count":len(unmatched_b),
    }
    
    return {
        "matched_pairs":matches,
        "unmatched_A":unmatched_a,
        "unmatched_B":unmatched_b,
        "summary":summary
    }


#run
report = reconcile(
    system_a,
    system_b,
    merchant_mapping)

print(report)

with open("reconciliation_report.json","w") as f:
    json.dump(report,f,indent=4)

print("Report generated successfully!")