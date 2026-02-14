import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sn8_fetcher_fixed import SN8SignalFetcher
from coinbase_connector import CoinbaseSignal
import json
from datetime import datetime, timezone
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ProductionAggregator:
    def __init__(self):
        self.coinbase = CoinbaseSignal()
        self.sn8 = SN8SignalFetcher()
    
    def generate_signal(self) -> dict:
        """Coinbase + SN8 Hybrid"""
        
        # Beide Quellen abfragen
        cb_data = self.coinbase.generate_signal()
        sn8_data = self.sn8.generate_signal()
        
        logger.info(f"Coinbase: {cb_data['signal']} ({cb_data.get('confidence', 0):.0%})")
        logger.info(f"SN8: {sn8_data['signal']} ({sn8_data['confidence']:.0%})")
        
        # Gewichtung: Coinbase 60%, SN8 40%
        cb_weight = 0.6
        sn8_weight = 0.4
        
        # Alignment prüfen
        aligned = cb_data['signal'] == sn8_data['signal']
        
        # Gewichtete Confidence
        if cb_data['signal'] == 'LONG':
            cb_score = cb_weight * cb_data['confidence']
        elif cb_data['signal'] == 'SHORT':
            cb_score = -cb_weight * cb_data['confidence']
        else:
            cb_score = 0
        
        if sn8_data['signal'] == 'LONG':
            sn8_score = sn8_weight * sn8_data['confidence']
        elif sn8_data['signal'] == 'SHORT':
            sn8_score = -sn8_weight * sn8_data['confidence']
        else:
            sn8_score = 0
        
        total_score = cb_score + sn8_score
        
        # Final Signal
        if total_score > 0.3:
            final_signal = 'LONG'
            confidence = abs(total_score)
        elif total_score < -0.3:
            final_signal = 'SHORT'
            confidence = abs(total_score)
        else:
            final_signal = 'NEUTRAL'
            confidence = 0.5
        
        # Boost wenn aligned
        if aligned and final_signal != 'NEUTRAL':
            confidence = min(confidence * 1.15, 1.0)
        
        return {
            'final_signal': final_signal,
            'confidence': round(confidence, 2),
            'price': cb_data.get('price', 0),
            'aligned': aligned,
            'sources': {
                'coinbase': {
                    'signal': cb_data['signal'],
                    'confidence': cb_data.get('confidence', 0),
                    'indicators': cb_data.get('indicators', {}),
                    'reasons': cb_data.get('reasons', [])
                },
                'sn8': {
                    'signal': sn8_data['signal'],
                    'confidence': sn8_data['confidence'],
                    'top_miners': sn8_data.get('top_miners', [])[:3]
                }
            },
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'recommendation': self._get_action(final_signal, confidence)
        }
    
    def _get_action(self, signal: str, conf: float) -> str:
        if conf < 0.5:
            return "⏳ WAIT"
        elif signal == "LONG":
            return f"🟢 BUY ({conf:.0%})"
        elif signal == "SHORT":
            return f"🔴 SELL ({conf:.0%})"
        return "⚪ HOLD"


if __name__ == "__main__":
    agg = ProductionAggregator()
    result = agg.generate_signal()
    print(json.dumps(result, indent=2))
