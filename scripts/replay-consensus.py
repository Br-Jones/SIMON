"""Offline replay of v0.9.1 inspector snapshots; no network or LLM calls.
Run from repo root: python scripts/replay-consensus.py benchmark.json
"""
import json,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from server.intelligence_consensus import consensus,context_for

def main():
    rows=json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
    for row in rows:
        events=[e for e in row.get("inspection",[]) if e.get("skill")=="consensus_replay"]
        for e in events:
            try:
                s=json.loads(e["query"])
                result=consensus(s["spec"],s["ranked"],s["docs"])
                print(json.dumps({"question":s["question"],"direct":result[0] if result else None,"context":[line for _,line in context_for(s["ranked"],s["docs"])]},ensure_ascii=True))
            except (ValueError,KeyError,TypeError) as exc:
                print("Snapshot unavailable or truncated:",type(exc).__name__)
        if not events:print("No v0.9.1 snapshot:",row.get("question",""))
if __name__=="__main__":main()
