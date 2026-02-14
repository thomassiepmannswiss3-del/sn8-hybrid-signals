import bittensor as bt
import numpy as np
import pandas as pd
from datetime import datetime, timezone
from typing import Dict, List
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EnhancedSN8Fetcher:
    """Verbessert mit Validator-Template Patterns"""
    
    def __init__(self):
        self.subtensor = bt.subtensor(network="finney")
        self.metagraph = None
        self.last_sync = None
        self.sync_interval = 300  # 5 Minuten
    
    def sync(self):
        """Metagraph aktualisieren"""
        now = datetime.now(timezone.utc)
        
        if (self.last_sync is None or 
            (now - self.last_sync).seconds > self.sync_interval):
            self.metagraph = self.subtensor.metagraph(netuid=8)
            self.last_sync = now
            logger.info(f"🔄 SN8 synced: {len(self.metagraph.uids)} miners")
        
        return self.metagraph
    
    def get_miner_scores(self) -> pd.DataFrame:
        """Detaillierte Miner-Bewertung"""
        mg = self.sync()
        
        data = []
        max_I = float(max(mg.I)) if max(mg.I) > 0 else 1
        max_E = float(max(mg.E)) if max(mg.E) > 0 else 1
        
        for i, uid in enumerate(mg.uids):
            # Normalisierte Scores (0-1)
            incentive_norm = float(mg.I[i]) / max_I
            consensus_norm = float(mg.C[i])
            emissions_norm = float(mg.E[i]) / max_E
            
            # Composite Score (gewichtet)
            score = (
                incentive_norm * 0.5 +
                consensus_norm * 0.3 +
                emissions_norm * 0.2
            )
            
            # Position basierend auf Score-Trend
            position = "LONG" if score > 0.6 else "SHORT" if score < 0.4 else "NEUTRAL"
            
            data.append({
                'uid': int(uid),
                'hotkey': str(mg.hotkeys[i])[:20],
                'incentive': float(mg.I[i]),
                'consensus': float(mg.C[i]),
                'emissions': float(mg.E[i]),
                'stake': float(mg.S[i]),
                'score': round(score, 4),
                'position': position,
                'rank': i
            })
        
        df = pd.DataFrame(data)
        return df.sort_values('score', ascending=False)
    
    def get_network_signal(self, top_n: int = 20) -> Dict:
        """Aggregiertes Signal aus Top-Minern"""
        miners = self.get_miner_scores()
        top = miners.head(top_n)
        
        long_count = (top['position'] == 'LONG').sum()
        short_count = (top['position'] == 'SHORT').sum()
        total = len(top)
        
        long_ratio = long_count / total if total > 0 else 0.5
        
        if long_ratio > 0.65:
            signal = "LONG"
            conf = long_ratio
        elif long_ratio < 0.35:
            signal = "SHORT"
            conf = 1 - long_ratio
        else:
            signal = "NEUTRAL"
            conf = 0.5
        
        return {
            'signal': signal,
            'confidence': round(conf, 2),
            'long_ratio': round(long_ratio, 2),
            'top_miners': top[['uid', 'score', 'position']].head(5).to_dict('records'),
            'total_stake': float(top['stake'].sum()),
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
    
    def generate_signal(self) -> Dict:
        """Wrapper für Kompatibilität mit Aggregator"""
        result = self.get_network_signal()
        return {
            'signal': result['signal'],
            'confidence': result['confidence'],
            'source': 'SN8_ENHANCED',
            'long_ratio': result['long_ratio'],
            'top_miners': result['top_miners'],
            'total_stake': result['total_stake'],
            'timestamp': result['timestamp']
        }


if __name__ == "__main__":
    import json
    fetcher = EnhancedSN8Fetcher()
    result = fetcher.generate_signal()
    print(json.dumps(result, indent=2))
