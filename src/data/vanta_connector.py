import re
import json
from datetime import datetime, timezone, timedelta
from typing import Dict, List, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class VantaLogParser:
    def __init__(self, log_path: str = "/data/home/.openclaw/workspace/minermonty/vanta_miner.log"):
        self.log_path = log_path
    
    def parse_log_entry(self, line: str) -> Optional[Dict]:
        """Einzelne Log-Zeile parsen"""
        # Pattern: [21:19:37] SS#1056 🔴 SHORT 0.10x $70,126 [micro_trend]
        pattern = r'\[[\d:]+\]\s+SS#(\d+)\s+([🔴🟢])\s+(SHORT|LONG)\s+([\d.]+)x\s+\$([\d,]+)\s+\[([^\]]+)\]'
        match = re.search(pattern, line)
        
        if match:
            return {
                'ss': int(match.group(1)),
                'emoji': match.group(2),
                'signal': match.group(3),
                'leverage': float(match.group(4)),
                'price': float(match.group(5).replace(',', '')),
                'strategy': match.group(6)
            }
        return None
    
    def read_recent_signals(self, last_n: int = 100) -> List[Dict]:
        """Letzte N Signale aus Logs lesen"""
        signals = []
        
        try:
            with open(self.log_path, 'r') as f:
                lines = f.readlines()
            
            # Letzte N Zeilen parsen
            for line in lines[-last_n*2:]:  # Buffer für non-matching lines
                parsed = self.parse_log_entry(line)
                if parsed:
                    signals.append(parsed)
            
            return signals[-last_n:]
            
        except Exception as e:
            logger.error(f"Error reading log: {e}")
            return []
    
    def analyze_bias(self, signals: List[Dict]) -> Dict:
        """Trend-Analyse der letzten Signale"""
        if not signals:
            return {'bias': 'NEUTRAL', 'confidence': 0}
        
        long_count = sum(1 for s in signals if s['signal'] == 'LONG')
        short_count = sum(1 for s in signals if s['signal'] == 'SHORT')
        total = long_count + short_count
        
        if total == 0:
            return {'bias': 'NEUTRAL', 'confidence': 0}
        
        long_ratio = long_count / total
        
        # Confidence basierend auf Konsens
        if long_ratio > 0.6:
            bias = 'LONG'
            confidence = long_ratio
        elif long_ratio < 0.4:
            bias = 'SHORT'
            confidence = 1 - long_ratio
        else:
            bias = 'NEUTRAL'
            confidence = 0.5
        
        # Durchschnittspreis
        avg_price = sum(s['price'] for s in signals) / len(signals)
        
        # Strategie-Mix
        strategies = {}
        for s in signals:
            strat = s['strategy']
            strategies[strat] = strategies.get(strat, 0) + 1
        
        return {
            'bias': bias,
            'confidence': round(confidence, 2),
            'long_count': long_count,
            'short_count': short_count,
            'total_signals': total,
            'long_ratio': round(long_ratio, 2),
            'avg_price': round(avg_price, 2),
            'strategies': strategies,
            'last_signal': signals[-1] if signals else None
        }
    
    def generate_signal(self, lookback_signals: int = 50) -> Dict:
        """Hauptmethode: Signal aus Vanta Logs"""
        signals = self.read_recent_signals(lookback_signals)
        analysis = self.analyze_bias(signals)
        
        return {
            'signal': analysis['bias'],
            'confidence': analysis['confidence'],
            'source': 'VANTA_MINER',
            'stats': {
                'recent_long': analysis.get('long_count', 0),
                'recent_short': analysis.get('short_count', 0),
                'total_analyzed': analysis.get('total_signals', 0),
                'avg_price': analysis.get('avg_price', 0)
            },
            'last_leverage': analysis.get('last_signal', {}).get('leverage', 0),
            'strategies': list(analysis.get('strategies', {}).keys())[:3],
            'timestamp': datetime.now(timezone.utc).isoformat()
        }


if __name__ == "__main__":
    vanta = VantaLogParser()
    result = vanta.generate_signal(lookback_signals=50)
    print(json.dumps(result, indent=2))
