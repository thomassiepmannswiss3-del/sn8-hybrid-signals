"""
Coinbase Signal Generator - basierend auf Price Action
"""
import requests
import numpy as np
import pandas as pd
from datetime import datetime, timezone, timedelta
from typing import Dict
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CoinbaseSignal:
    """Generiert Trading-Signale aus Coinbase Marktdaten"""
    
    def __init__(self):
        self.base_url = "https://api.exchange.coinbase.com"
    
    def get_btc_price(self) -> float:
        """Aktueller BTC Preis"""
        try:
            r = requests.get(f"{self.base_url}/products/BTC-USD/ticker", timeout=10)
            return float(r.json()['price'])
        except Exception as e:
            logger.error(f"Price fetch error: {e}")
            return 0.0
    
    def get_btc_klines(self, granularity: int = 3600, limit: int = 50) -> pd.DataFrame:
        """BTC Candles - granularity in seconds (3600 = 1h)"""
        try:
            end = datetime.now(timezone.utc)
            start = end - timedelta(seconds=granularity * limit)
            
            url = f"{self.base_url}/products/BTC-USD/candles"
            params = {
                "start": start.isoformat(),
                "end": end.isoformat(),
                "granularity": granularity
            }
            
            r = requests.get(url, params=params, timeout=15)
            data = r.json()
            
            if not data or not isinstance(data, list):
                return pd.DataFrame()
            
            # Coinbase format: [time, low, high, open, close, volume]
            df = pd.DataFrame(data, columns=['time', 'low', 'high', 'open', 'close', 'volume'])
            df['time'] = pd.to_datetime(df['time'], unit='s')
            df = df.sort_values('time').reset_index(drop=True)
            
            return df
        except Exception as e:
            logger.error(f"Klines fetch error: {e}")
            return pd.DataFrame()
    
    def get_signal(self) -> Dict:
        """Generiert Trading-Signal"""
        df = self.get_btc_klines(3600, 50)
        
        if df.empty or len(df) < 20:
            return {
                "signal": "NEUTRAL",
                "confidence": 0.0,
                "price": self.get_btc_price(),
                "reason": "Insufficient data",
                "source": "Coinbase"
            }
        
        close = df['close'].values.astype(float)
        volume = df['volume'].values.astype(float)
        
        # RSI
        delta = np.diff(close)
        gains = np.where(delta > 0, delta, 0)
        losses = np.where(delta < 0, -delta, 0)
        
        avg_gain = np.mean(gains[-14:])
        avg_loss = np.mean(losses[-14:])
        
        if avg_loss == 0:
            rsi = 100
        else:
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
        
        # Moving Averages
        ma_fast = np.mean(close[-7:])
        ma_slow = np.mean(close[-21:])
        
        # Volume
        vol_recent = np.mean(volume[-5:])
        vol_avg = np.mean(volume[-20:])
        vol_spike = vol_recent / vol_avg if vol_avg > 0 else 1.0
        
        # Price changes
        price_change_1h = (close[-1] - close[-2]) / close[-2] * 100 if len(close) >= 2 else 0
        price_change_4h = (close[-1] - close[-5]) / close[-5] * 100 if len(close) >= 5 else 0
        
        # Signal Logic
        signals = []
        reasons = []
        
        # RSI
        if rsi < 30:
            signals.append(1)
            reasons.append(f"RSI oversold ({rsi:.1f})")
        elif rsi > 70:
            signals.append(-1)
            reasons.append(f"RSI overbought ({rsi:.1f})")
        else:
            signals.append(0)
        
        # Anti-MA (mean reversion)
        if ma_fast < ma_slow * 0.995:
            signals.append(1)
            reasons.append("MA reversion (bullish)")
        elif ma_fast > ma_slow * 1.005:
            signals.append(-1)
            reasons.append("MA reversion (bearish)")
        else:
            signals.append(0)
        
        if vol_spike > 1.5:
            reasons.append(f"High volume ({vol_spike:.1f}x)")
        
        # Aggregate
        avg_signal = np.mean(signals)
        
        if avg_signal > 0.3:
            final_signal = "LONG"
            confidence = min(0.5 + abs(avg_signal) * 0.3, 0.9)
        elif avg_signal < -0.3:
            final_signal = "SHORT"
            confidence = min(0.5 + abs(avg_signal) * 0.3, 0.9)
        else:
            final_signal = "NEUTRAL"
            confidence = 0.5
        
        if vol_spike > 1.5 and final_signal != "NEUTRAL":
            confidence = min(confidence + 0.1, 0.95)
        
        if not reasons:
            reasons.append("Mixed signals")
        
        return {
            "signal": final_signal,
            "confidence": round(confidence, 2),
            "price": round(close[-1], 2),
            "rsi": round(rsi, 1),
            "ma_fast": round(ma_fast, 2),
            "ma_slow": round(ma_slow, 2),
            "volume_spike": round(vol_spike, 2),
            "price_change_1h": round(price_change_1h, 2),
            "price_change_4h": round(price_change_4h, 2),
            "reasons": reasons,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "source": "Coinbase"
        }


if __name__ == "__main__":
    import json
    cb = CoinbaseSignal()
    signal = cb.get_signal()
    print(json.dumps(signal, indent=2))
