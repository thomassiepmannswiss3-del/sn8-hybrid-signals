"""
SN8 Signal Agent - Data Client
Holt Daten von Coinbase API
"""
import pandas as pd
import numpy as np
import json
import requests
from datetime import datetime, timedelta
from typing import Dict, List, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SN8DataClient:
    """Holt BTC Daten von Coinbase für Signal-Generierung"""
    
    def __init__(self):
        self.base_url = "https://api.exchange.coinbase.com"
        
    def get_btc_price(self) -> float:
        """Aktueller BTC Preis von Coinbase"""
        try:
            r = requests.get(f"{self.base_url}/products/BTC-USD/ticker", timeout=10)
            return float(r.json()['price'])
        except Exception as e:
            logger.error(f"Price fetch error: {e}")
            return 0.0
    
    def get_btc_klines(self, granularity: int = 3600, limit: int = 50) -> pd.DataFrame:
        """
        BTC Candles für Analyse
        granularity: 60, 300, 900, 3600, 21600, 86400 (seconds)
        """
        try:
            end = datetime.utcnow()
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
                logger.error(f"Invalid candle data: {data}")
                return pd.DataFrame()
            
            # Coinbase format: [time, low, high, open, close, volume]
            df = pd.DataFrame(data, columns=['time', 'low', 'high', 'open', 'close', 'volume'])
            df['time'] = pd.to_datetime(df['time'], unit='s')
            df = df.sort_values('time').reset_index(drop=True)
            
            return df
        except Exception as e:
            logger.error(f"Error fetching klines: {e}")
            return pd.DataFrame()
    
    def calculate_signals(self) -> Dict:
        """
        Generiert Trading-Signal basierend auf:
        1. RSI (Relative Strength Index)
        2. Anti-MA (Mean Reversion)
        3. Volume Analysis
        """
        df = self.get_btc_klines(3600, 50)  # 1h candles
        
        if df.empty or len(df) < 20:
            return {
                "signal": "NEUTRAL", 
                "confidence": 0.0, 
                "reason": "Insufficient data",
                "price": self.get_btc_price(),
                "rsi": 50,
                "ma_fast": 0,
                "ma_slow": 0,
                "volume_spike": 1.0,
                "price_change_1h": 0,
                "price_change_4h": 0,
                "reasons": ["No data available"],
                "timestamp": datetime.utcnow().isoformat()
            }
        
        close = df['close'].values.astype(float)
        volume = df['volume'].values.astype(float)
        
        # RSI berechnen
        delta = np.diff(close)
        gains = np.where(delta > 0, delta, 0)
        losses = np.where(delta < 0, -delta, 0)
        
        avg_gain = np.mean(gains[-14:]) if len(gains) >= 14 else np.mean(gains)
        avg_loss = np.mean(losses[-14:]) if len(losses) >= 14 else np.mean(losses)
        
        if avg_loss == 0:
            rsi = 100
        else:
            rs = avg_gain / avg_loss
            rsi = 100 - (100 / (1 + rs))
        
        # Moving Averages
        ma_fast = np.mean(close[-7:])   # 7h MA
        ma_slow = np.mean(close[-21:])  # 21h MA
        
        # Volume Trend
        vol_recent = np.mean(volume[-5:])
        vol_avg = np.mean(volume[-20:])
        vol_spike = vol_recent / vol_avg if vol_avg > 0 else 1.0
        
        # Price momentum
        price_change_1h = (close[-1] - close[-2]) / close[-2] * 100 if len(close) >= 2 else 0
        price_change_4h = (close[-1] - close[-5]) / close[-5] * 100 if len(close) >= 5 else 0
        
        # Signal Logic
        signals = []
        reasons = []
        
        # RSI Signal
        if rsi < 30:
            signals.append(1)  # Oversold → LONG
            reasons.append(f"RSI oversold ({rsi:.1f})")
        elif rsi > 70:
            signals.append(-1)  # Overbought → SHORT
            reasons.append(f"RSI overbought ({rsi:.1f})")
        else:
            signals.append(0)
        
        # MA Crossover Signal (ANTI-MA weil mean-reverting!)
        if ma_fast < ma_slow * 0.995:  # Fast unter Slow
            signals.append(1)  # Expect reversion UP → LONG
            reasons.append("MA reversion (bullish)")
        elif ma_fast > ma_slow * 1.005:  # Fast über Slow
            signals.append(-1)  # Expect reversion DOWN → SHORT
            reasons.append("MA reversion (bearish)")
        else:
            signals.append(0)
        
        # Volume confirmation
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
        
        # Volume boost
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
            "timestamp": datetime.utcnow().isoformat()
        }


def format_telegram_signal(signal_data: Dict) -> str:
    """Formatiert Signal für Telegram"""
    emoji = {"LONG": "🟢", "SHORT": "🔴", "NEUTRAL": "⚪"}
    
    msg = f"""
{emoji.get(signal_data['signal'], '⚪')} **BTC Signal: {signal_data['signal']}**

💰 Price: ${signal_data['price']:,.2f}
📊 Confidence: {signal_data['confidence']*100:.0f}%
📈 RSI: {signal_data['rsi']}
📉 1h Change: {signal_data['price_change_1h']:+.2f}%
📉 4h Change: {signal_data['price_change_4h']:+.2f}%

🔍 Reasons:
{chr(10).join('• ' + r for r in signal_data['reasons'])}

⏰ {signal_data['timestamp'][:19]} UTC
"""
    return msg.strip()


if __name__ == "__main__":
    client = SN8DataClient()
    
    print("=== BTC Price ===")
    price = client.get_btc_price()
    print(f"${price:,.2f}")
    
    print("\n=== Trading Signal ===")
    signal = client.calculate_signals()
    print(json.dumps(signal, indent=2))
    
    print("\n=== Telegram Format ===")
    print(format_telegram_signal(signal))
