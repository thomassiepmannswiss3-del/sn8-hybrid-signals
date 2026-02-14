import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from coinbase_connector import CoinbaseSignal
from sn8_fetcher_fixed import SN8SignalFetcher
from vanta_connector import VantaLogParser
import json
from datetime import datetime, timezone
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FinalAggregator:
    def __init__(self):
        self.coinbase = CoinbaseSignal()
        self.sn8 = SN8SignalFetcher()
        self.vanta = VantaLogParser()
        
        # Gewichtung
        self.weights = {
            'coinbase': 0.40,  # Technische Analyse
            'sn8': 0.35,       # Miner Konsens
            'vanta': 0.25     # Eigene Predictions
        }
    
    def generate_signal(self) -> dict:
        """3-Source Aggregation"""
        
        # Alle Quellen abfragen
        cb = self.coinbase.generate_signal()
        sn8 = self.sn8.generate_signal()
        vanta = self.vanta.generate_signal(lookback_signals=50)
        
        logger.info(f"Coinbase: {cb['signal']} ({cb.get('confidence', 0):.0%})")
        logger.info(f"SN8: {sn8['signal']} ({sn8['confidence']:.0%})")
        logger.info(f"Vanta: {vanta['signal']} ({vanta['confidence']:.0%})")
        
        # Aggregation
        sources = {
            'coinbase': {'signal': cb['signal'], 'conf': cb.get('confidence', 0), 'weight': self.weights['coinbase']},
            'sn8': {'signal': sn8['signal'], 'conf': sn8['confidence'], 'weight': self.weights['sn8']},
            'vanta': {'signal': vanta['signal'], 'conf': vanta['confidence'], 'weight': self.weights['vanta']}
        }
        
        # Gewichteter Score
        long_score = 0
        short_score = 0
        
        for name, data in sources.items():
            if data['signal'] == 'LONG':
                long_score += data['weight'] * data['conf']
            elif data['signal'] == 'SHORT':
                short_score += data['weight'] * data['conf']
        
        # Alignment Check
        all_long = all(s['signal'] == 'LONG' for s in sources.values())
        all_short = all(s['signal'] == 'SHORT' for s in sources.values())
        aligned = all_long or all_short
        
        # Final Signal
        threshold = 0.35
        
        if long_score > short_score and long_score > threshold:
            final = 'LONG'
            conf = long_score
        elif short_score > long_score and short_score > threshold:
            final = 'SHORT'
            conf = short_score
        else:
            final = 'NEUTRAL'
            conf = max(long_score, short_score, 0.5)
        
        # Boost bei Alignment
        if aligned:
            conf = min(conf * 1.2, 1.0)
        
        return {
            'final_signal': final,
            'confidence': round(conf, 2),
            'price': cb.get('price', 0),
            'aligned': aligned,
            'sources': {
                'coinbase': {
                    'signal': cb['signal'],
                    'confidence': cb.get('confidence', 0),
                    'indicators': cb.get('indicators', {})
                },
                'sn8': {
                    'signal': sn8['signal'],
                    'confidence': sn8['confidence']
                },
                'vanta': {
                    'signal': vanta['signal'],
                    'confidence': vanta['confidence'],
                    'stats': vanta.get('stats', {})
                }
            },
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'recommendation': self._action(final, conf, aligned)
        }
    
    def _action(self, signal: str, conf: float, aligned: bool) -> str:
        emoji = "🟢" if signal == "LONG" else "🔴" if signal == "SHORT" else "⚪"
        align_text = " ✅ ALIGNED" if aligned else ""
        
        if conf < 0.5:
            return "⏳ WAIT"
        return f"{emoji} {signal} ({conf:.0%}){align_text}"


if __name__ == "__main__":
    agg = FinalAggregator()
    result = agg.generate_signal()
    print(json.dumps(result, indent=2))
