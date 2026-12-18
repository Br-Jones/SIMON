"""Optional isolated neural process. No model downloads during inference."""
import json,sys,os
os.environ["HF_HUB_DISABLE_TELEMETRY"]="1"
from sentence_transformers import SentenceTransformer,CrossEncoder
EMBED="sentence-transformers/all-MiniLM-L6-v2"
RERANK="cross-encoder/ms-marco-MiniLM-L6-v2"
device=os.getenv("SIMON_RETRIEVAL_DEVICE","cpu")
if "--setup" in sys.argv:
    e=SentenceTransformer(EMBED,device=device,trust_remote_code=False)
    r=CrossEncoder(RERANK,device=device,trust_remote_code=False)
    print("Embedding smoke test:",e.encode(["test"]).shape)
    print("Reranker smoke test:",r.predict([("test","test passage")]))
else:
    request=json.load(sys.stdin)
    q=request["question"];texts=request["texts"]
    if request["action"]=="embed":
        e=SentenceTransformer(EMBED,device=device,local_files_only=True,trust_remote_code=False)
        v=e.encode([q]+texts,normalize_embeddings=True,show_progress_bar=False)
        scores=(v[1:]@v[0]).tolist()
    elif request["action"]=="rerank":
        r=CrossEncoder(RERANK,device=device,local_files_only=True,trust_remote_code=False)
        scores=r.predict([(q,t) for t in texts],show_progress_bar=False).tolist()
    else:raise ValueError("unknown action")
    print(json.dumps(scores))
