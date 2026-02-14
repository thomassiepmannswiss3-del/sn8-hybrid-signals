"""
Hybrid Signal Aggregator - Kombiniert Coinbase + SN8 Metagraph
"""
import json
from datetime import datetime, timezone
from typing import Dict
import logging
import sys
import os

# Add parent dir to path for imports
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from sn8_fetcher_fixed import SN8SignalFetcher
from coinbase_signal import CoinbaseSignal

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class HybridSignalAggregator:
    """Kombiniert Coinbase Price-Action mit SN8 Miner-Konsens"""
    
    def __init__(self):
        logger.info("Initializing Hybrid Aggregator...")
        self.coinbase = CoinbaseSignal()
        self.sn8 = SN8SignalFetcher()
        logger.info("✅ Both signal sources ready")
    
    def generate_signal(self) -> Dict:
        """Kombiniert Coinbase + SN8"""
        
        # 1. Coinbase Signal (60% weight)
        logger.info("Fetching Coinbase signal...")
        coinbase_data = self.coinbase.get_signal()
        
        # 2. SN8 Signal (40% weight)
        logger.info("Fetching SN8 signal...")
        sn8_data = self.sn8.generate_signal(top_n=20)
        
        # 3. Aggregation
        return self._aggregate(coinbase_data, sn8_data)
    
    def _aggregate(self, coinbase: Dict, sn8: Dict) -> Dict:
        """Gewichtete Kombination"""
        
        cb_weight = 0.6
        sn8_weight = 0.4
        
        cb_signal = coinbase.get('signal', 'NEUTRAL')
        sn8_signal = sn8.get('signal', 'NEUTRAL')
        cb_conf = coinbase.get('confidence', 0.5)
        sn8_conf = sn8.get('confidence', 0.5)
        
        # Signal-Matrix
        sources = {
            'coinbase': {'signal': cb_signal, 'confidence': cb_conf, 'weight': cb_weight},
            'sn8': {'signal': sn8_signal, 'confidence': sn8_conf, 'weight': sn8_weight}
        }
        
        # Alignment-Check
        aligned = cb_signal == sn8_signal
        
        if aligned and sn8_signal != 'NEUTRAL':
            # Beide sagen gleich → Confidence boost
            final_conf = min((cb_conf * cb_weight + sn8_conf * sn8_weight) * 1.2, 0.95)
            final_signal = cb_signal
            consensus = "STRONG"
        elif sn8_signal == 'NEUTRAL':
            # SN8 neutral → Coinbase führt
            final_conf = cb_conf * 0.9
            final_signal = cb_signal
            consensus = "COINBASE_ONLY"
        elif cb_signal == 'NEUTRAL':
            # Coinbase neutral → SN8 führt (mit Vorsicht)
            final_conf = sn8_conf * 0.7
            final_signal = sn8_signal
            consensus = "SN8_ONLY"
        else:
            # Konflikt → Coinbase hat Veto, aber reduzierte Confidence
            final_conf = max(cb_conf, sn8_conf) * 0.5
            final_signal = cb_signal
            consensus = "CONFLICT"
        
        return {
            "signal": final_signal,
            "confidence": round(final_conf, 2),
            "consensus": consensus,
            "aligned": aligned,
            "sources": sources,
            "price": coinbase.get('price'),
            "rsi": coinbase.get('rsi'),
            "reasons": coinbase.get('reasons', []),
            "sn8_reason": sn8.get('reason', sn8.get('positive_ratio', 'N/A')),
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "recommendation": self._get_recommendation(final_signal, final_conf, consensus)
        }
    
    def _get_recommendation(self, signal: str, confidence: float, consensus: str) -> str:
        """Generiert Action-Empfehlung"""
        
        if confidence < 0.4:
            return "⚪ WAIT - Low confidence"
        elif consensus == "CONFLICT":
            return "⚠️ CAUTION - Conflicting signals"
        elif signal == "LONG":
            if confidence >= 0.7:
                return f"🟢 STRONG BUY ({confidence:.0%})"
            else:
                return f"🟡 LEAN LONG ({confidence:.0%})"
        elif signal == "SHORT":
            if confidence >= 0.7:
                return f"🔴 STRONG SELL ({confidence:.0%})"
            else:
                return f"🟠 LEAN SHORT ({confidence:.0%})"
        return "⚪ HOLD"
    
    def format_telegram(self, result: Dict) -> str:
        """Formatiert für Telegram"""
        emoji = {"LONG": "🟢", "SHORT": "🔴", "NEUTRAL": "⚪"}
        
        msg = f"""
{emoji.get(result['signal'], '⚪')} **HYBRID SIGNAL: {result['signal']}**

💰 BTC Price: ${result.get('price', 0):,.2f}
📊 Confidence: {result['confidence']*100:.0f}%
🤝 Consensus: {result['consensus']}

📈 RSI: {result.get('rsi', 'N/A')}
🔍 Reasons: {', '.join(result.get('reasons', ['N/A']))}

**Sources:**
• Coinbase: {result['sources']['coinbase']['signal']} ({result['sources']['coinbase']['confidence']:.0%})
• SN8 Miners: {result['sources']['sn8']['signal']} ({result['sources']['sn8']['confidence']:.0%})

**{result['recommendation']}**

⏰ {result['timestamp'][:19]} UTC
"""
        return msg.strip()


if __name__ == "__main__":
    agg = HybridSignalAggregator()
    
    print("=== HYBRID SIGNAL ===")
    result = agg.generate_signal()
    print(json.dumps(result, indent=2))
    
    print("\n=== TELEGRAM FORMAT ===")
    print(agg.format_telegram(result))
