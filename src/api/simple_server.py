from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
import uvicorn
import sys
import os

base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, base_dir)
sys.path.insert(0, os.path.join(base_dir, 'data'))
sys.path.insert(0, os.path.join(base_dir, 'core'))

from data.intelligent_aggregator import IntelligentAggregator
import asyncio
import json
from datetime import datetime, timezone

app = FastAPI(
    title="SN8 Signal Agent API",
    description="AI-powered BTC trading signals with 3-source consensus",
    version="1.0.0"
)

aggregator = None

@app.on_event("startup")
async def startup():
    global aggregator
    aggregator = IntelligentAggregator()
    print("🚀 API Server started")

@app.get("/")
async def root():
    return {
        "agent": "SN8-Hybrid-Signals",
        "version": "1.0.0",
        "status": "running",
        "endpoints": ["/signals/latest", "/signals/request", "/health"]
    }

@app.get("/signals/latest")
async def get_latest():
    """Letztes generiertes Signal"""
    try:
        signals_dir = os.path.join(os.path.dirname(os.path.dirname(base_dir)), 'signals_output')
        with open(os.path.join(signals_dir, 'latest_signal.json'), 'r') as f:
            return json.load(f)
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="No signal available yet")
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/signals/request")
async def request_signal():
    """Neues Signal generieren (paid endpoint)"""
    try:
        signal = await aggregator.generate_signal()
        return {
            "signal": signal,
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "payment_info": {
                "price": 0.1,
                "currency": "TAO",
                "wallet": "5DerpGQyYzB1QvLC1EijvZSHEnMhZR6ExEKEczrjoEdG5uHj"
            }
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/health")
async def health():
    """Health check für Moltlaunch"""
    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "sources": {
            "coinbase": "active",
            "sn8": "active", 
            "vanta": "active"
        },
        "rl_enabled": True,
        "auto_healing": True
    }

@app.get("/signals/history")
async def get_history(limit: int = 10):
    """Letzte N Signale"""
    try:
        signals_dir = os.path.join(os.path.dirname(os.path.dirname(base_dir)), 'signals_output')
        history_path = os.path.join(signals_dir, 'signal_history.jsonl')
        
        signals = []
        with open(history_path, 'r') as f:
            for line in f:
                if line.strip():
                    signals.append(json.loads(line))
        
        return {"signals": signals[-limit:], "total": len(signals)}
    except FileNotFoundError:
        return {"signals": [], "total": 0}


if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8000)
