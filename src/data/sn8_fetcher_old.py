import bittensor as bt
import pandas as pd
import numpy as np
from datetime import datetime, timezone
from typing import Dict
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SN8SignalFetcher:
    def __init__(self):
        self.subtensor = bt.subtensor(network="finney")
        self.metagraph = self.subtensor.metagraph(netuid=8)
        self.max_incentive = float(max(self.metagraph.I)) if len(self.metagraph.I) > 0 else 1.0
        self.max_emissions = float(max(self.metagraph.E)) if len(self.metagraph.E) > 0 else 1.0
        logger.info(f"SN8 connected: {len(self.metagraph.uids)} miners")
    
    def get_miner_performance(self) -> pd.DataFrame:
        data = []
        for uid in range(len(self.metagraph.uids)):
            incentive = float(self.metagraph.I[uid])
            emissions = float(self.metagraph.E[uid])
            consensus = float(self.metagraph.C[uid])
            
            # NEU: Score ohne Trust (das ist Validator-Metrik)
            # Incentive = Haupt-Metrik für Miner
            # Consensus = Zusätzliche Qualität
            # Emissions = Historische Performance
            score = incentive * (1 + consensus) * (1 + emissions / max(self.max_emissions, 0.001))
            
            # Simulierte Returns basierend auf Incentive-Ranking
            incentive_rank = incentive / self.max_incentive if self.max_incentive > 0 else 0
            recent_return = (incentive_rank - 0.5) * 0.2  # -10% bis +10%
            
            data.append({
                'uid': uid,
                'hotkey': self.metagraph.hotkeys[uid][:20] + "...",
                'incentive': round(incentive, 6),
                'emissions': round(emissions, 6),
                'consensus': round(consensus, 4),
                'score': round(score, 6),
                'recent_return': round(recent_return, 4),
                'incentive_rank': round(incentive_rank, 2)
            })
        
        df = pd.DataFrame(data)
        return df.sort_values('score', ascending=False).reset_index(drop=True)
    
    def generate_signal(self, top_n: int = 20) -> Dict:
        miners = self.get_miner_performance()
        top_miners = miners.head(top_n)
        
        if len(top_miners) == 0:
            return self._neutral_signal("No miners found")
        
        # Top-Miner haben positive Returns?
        positive_ratio = (top_miners['recent_return'] > 0).mean()
        avg_return = top_miners['recent_return'].mean()
        
        # Signal-Logik
        if positive_ratio > 0.6 and avg_return > 0.02:
            signal = "LONG"
            confidence = positive_ratio
            strength = min(abs(avg_return) * 5, 1.0)
        elif positive_ratio < 0.4 and avg_return < -0.02:
            signal = "SHORT"
            confidence = 1 - positive_ratio
            strength = min(abs(avg_return) * 5, 1.0)
        else:
            return self._neutral_signal(f"Mixed signals: {positive_ratio:.0%} positive")
        
        return {
            "signal": signal,
            "confidence": round(confidence, 2),
            "strength": round(strength, 2),
            "positive_ratio": round(positive_ratio, 2),
            "avg_return": round(avg_return, 4),
            "top_miners": top_miners[['uid', 'incentive', 'score', 'recent_return']].head(5).to_dict('records'),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": "SN8_Metagraph"
        }
    
    def _neutral_signal(self, reason: str) -> Dict:
        return {
            "signal": "NEUTRAL",
            "confidence": 0.5,
            "strength": 0.0,
            "reason": reason,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }


if __name__ == "__main__":
    import json
    fetcher = SN8SignalFetcher()
    
    print("=== SN8 Signal (FIXED) ===")
    signal = fetcher.generate_signal(top_n=20)
    print(json.dumps(signal, indent=2, default=str))
    
    print("\n=== Top 10 Miners ===")
    miners = fetcher.get_miner_performance()
    print(miners[['uid', 'incentive', 'consensus', 'score', 'recent_return']].head(10).to_string())
