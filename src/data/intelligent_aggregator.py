import sys
import os

# Fix imports
base_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(base_dir, 'core'))

import asyncio
import json
from datetime import datetime, timezone
import logging

from coinbase_connector import CoinbaseSignal
from sn8_fetcher_fixed import SN8SignalFetcher
from vanta_connector import VantaLogParser
from auto_healing import AutoHealingSystem
from rl_optimizer import SignalRLOptimizer

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class IntelligentAggregator:
    def __init__(self):
        self.coinbase = CoinbaseSignal()
        self.sn8 = SN8SignalFetcher()
        self.vanta = VantaLogParser()
        self.healing = AutoHealingSystem()
        self.rl = SignalRLOptimizer()
        
        self.base_weights = {
            'coinbase': 0.40,
            'sn8': 0.35,
            'vanta': 0.25
        }
    
    async def generate_signal(self) -> dict:
        """Smart Aggregation mit Healing + RL"""
        
        # Dynamische Gewichte vom RL
        rl_weights = self.rl.get_dynamic_weights()
        
        # Merge: 70% RL, 30% Baseline
        weights = {}
        for source in self.base_weights:
            weights[source] = 0.7 * rl_weights.get(source, self.base_weights[source]) + \
                             0.3 * self.base_weights[source]
        
        # Normalisieren
        total = sum(weights.values())
        weights = {k: v/total for k, v in weights.items()}
        
        logger.info(f"🧠 RL Weights: cb={weights['coinbase']:.2f} sn8={weights['sn8']:.2f} vanta={weights['vanta']:.2f}")
        
        sources = {}
        
        # Coinbase
        cb_result = await self.healing.execute_with_healing(
            'coinbase',
            lambda: self.coinbase.generate_signal(),
            lambda: {'signal': 'NEUTRAL', 'confidence': 0.5, 'price': 0}
        )
        if cb_result:
            sources['coinbase'] = {
                'signal': cb_result['signal'],
                'confidence': cb_result.get('confidence', 0) * self.rl.get_confidence_boost('coinbase'),
                'indicators': cb_result.get('indicators', {}),
                'price': cb_result.get('price', 0),
                'weight': weights['coinbase']
            }
        
        # SN8
        sn8_result = await self.healing.execute_with_healing(
            'sn8',
            lambda: self.sn8.generate_signal(),
            lambda: {'signal': 'NEUTRAL', 'confidence': 0.5}
        )
        if sn8_result:
            sources['sn8'] = {
                'signal': sn8_result['signal'],
                'confidence': sn8_result['confidence'] * self.rl.get_confidence_boost('sn8'),
                'weight': weights['sn8']
            }
        
        # Vanta
        vanta_result = await self.healing.execute_with_healing(
            'vanta',
            lambda: self.vanta.generate_signal(50),
            lambda: {'signal': 'NEUTRAL', 'confidence': 0.5}
        )
        if vanta_result:
            sources['vanta'] = {
                'signal': vanta_result['signal'],
                'confidence': vanta_result['confidence'] * self.rl.get_confidence_boost('vanta'),
                'stats': vanta_result.get('stats', {}),
                'weight': weights['vanta']
            }
        
        # Aggregation
        result = self._aggregate(sources)
        
        # Record für RL
        self.rl.record_signal(
            result['timestamp'],
            sources,
            result['final_signal'],
            result['confidence']
        )
        
        # Add metadata
        result['health'] = self.healing.get_health_report()
        result['rl_performance'] = self.rl.evaluate_recent_performance(24)
        
        return result
    
    def _aggregate(self, sources: dict) -> dict:
        """Gewichtete Aggregation"""
        long_score = 0
        short_score = 0
        
        for name, data in sources.items():
            w = data['weight']
            c = data['confidence']
            
            if data['signal'] == 'LONG':
                long_score += w * c
            elif data['signal'] == 'SHORT':
                short_score += w * c
        
        # Alignment
        signals = [s['signal'] for s in sources.values()]
        all_long = all(s == 'LONG' for s in signals)
        all_short = all(s == 'SHORT' for s in signals)
        aligned = all_long or all_short
        
        # Final
        threshold = 0.30
        
        if long_score > short_score and long_score > threshold:
            final = 'LONG'
            conf = long_score
        elif short_score > long_score and short_score > threshold:
            final = 'SHORT'
            conf = short_score
        else:
            final = 'NEUTRAL'
            conf = max(long_score, short_score, 0.5)
        
        if aligned:
            conf = min(conf * 1.25, 1.0)
        
        return {
            'final_signal': final,
            'confidence': round(conf, 2),
            'price': sources.get('coinbase', {}).get('price', 0),
            'aligned': aligned,
            'sources': {k: {
                'signal': v['signal'],
                'confidence': round(v['confidence'], 2),
                'weight': round(v['weight'], 2)
            } for k, v in sources.items()},
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'recommendation': self._action(final, conf, aligned)
        }
    
    def _action(self, signal: str, conf: float, aligned: bool) -> str:
        emoji = "🟢" if signal == "LONG" else "🔴" if signal == "SHORT" else "⚪"
        align = " ✅" if aligned else ""
        return f"{emoji} {signal} ({conf:.0%}){align}"


if __name__ == "__main__":
    agg = IntelligentAggregator()
    result = asyncio.run(agg.generate_signal())
    print(json.dumps(result, indent=2))
