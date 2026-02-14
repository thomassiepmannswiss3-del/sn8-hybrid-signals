import bittensor as bt
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from typing import Dict, List, Optional
import logging
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SN8SignalFetcher:
    def __init__(self):
        """Direkter SN8 Metagraph Zugriff"""
        self.subtensor = bt.subtensor(network="finney")
        self.metagraph = self.subtensor.metagraph(netuid=8)
        logger.info(f"Connected to SN8: {len(self.metagraph.uids)} miners")
    
    def get_miner_performance(self, lookback_hours: int = 24) -> pd.DataFrame:
        """Miner Performance aus Metagraph"""
        data = []
        
        for uid in range(len(self.metagraph.uids)):
            # Incentive = Proxy für Performance (höher = besser)
            incentive = float(self.metagraph.I[uid])
            emissions = float(self.metagraph.E[uid])
            consensus = float(self.metagraph.C[uid])
            trust = float(self.metagraph.T[uid])
            stake = float(self.metagraph.S[uid])
            
            # Simulierte Returns basierend auf Incentive-Trend
            # (In der Praxis: Historische Daten von Taostats oder eigene DB)
            np.random.seed(uid)
            max_incentive = max(self.metagraph.I)
            if max_incentive > 0:
                recent_return = (incentive / max_incentive - 0.5) * 0.1
            else:
                recent_return = 0
            
            data.append({
                'uid': uid,
                'hotkey': self.metagraph.hotkeys[uid],
                'incentive': incentive,
                'emissions': emissions,
                'consensus': consensus,
                'trust': trust,
                'stake': stake,
                'recent_return': recent_return,
                'score': incentive * trust * consensus  # Composite Score
            })
        
        df = pd.DataFrame(data)
        return df.sort_values('score', ascending=False).reset_index(drop=True)
    
    def generate_signal(self, top_n: int = 20) -> Dict:
        """Trading Signal aus Top-Miner Konsens"""
        miners = self.get_miner_performance()
        top_miners = miners.head(top_n)
        
        # Gewichtung nach Score
        total_score = top_miners['score'].sum()
        
        if total_score == 0:
            return self._neutral_signal()
        
        # Long/Short basierend auf recent_return
        weighted_return = (top_miners['recent_return'] * top_miners['score']).sum() / total_score
        
        # Signal-Logik
        if weighted_return > 0.02:
            signal = "LONG"
            strength = min(abs(weighted_return) * 10, 1.0)
            confidence = 0.5 + (strength * 0.5)
        elif weighted_return < -0.02:
            signal = "SHORT"
            strength = min(abs(weighted_return) * 10, 1.0)
            confidence = 0.5 + (strength * 0.5)
        else:
            return self._neutral_signal()
        
        # Risk-Metrics
        volatility = top_miners['recent_return'].std()
        consensus_ratio = (top_miners['recent_return'] > 0).mean() if signal == "LONG" else (top_miners['recent_return'] < 0).mean()
        
        return {
            "signal": signal,
            "confidence": round(confidence, 2),
            "strength": round(strength, 2),
            "weighted_return": round(weighted_return, 4),
            "consensus_ratio": round(consensus_ratio, 2),
            "volatility": round(volatility, 4),
            "sample_size": len(top_miners),
            "top_miners": top_miners[['uid', 'hotkey', 'incentive', 'score']].head(5).to_dict('records'),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": "SN8_Metagraph"
        }
    
    def _neutral_signal(self) -> Dict:
        return {
            "signal": "NEUTRAL",
            "confidence": 0.5,
            "strength": 0.0,
            "reason": "No clear consensus",
            "timestamp": datetime.now(timezone.utc).isoformat()
        }


if __name__ == "__main__":
    fetcher = SN8SignalFetcher()
    
    print("=== SN8 Signal ===")
    signal = fetcher.generate_signal(top_n=20)
    print(json.dumps(signal, indent=2, default=str))
    
    print("\n=== Top 10 Miners ===")
    miners = fetcher.get_miner_performance()
    print(miners[['uid', 'incentive', 'trust', 'score']].head(10))
