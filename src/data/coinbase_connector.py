import requests
import pandas as pd
import numpy as np
from datetime import datetime, timezone, timedelta
from typing import Dict, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class CoinbaseSignal:
    def __init__(self):
        self.base_url = "https://api.exchange.coinbase.com"
        self.product = "BTC-USD"
    
    def get_price(self) -> float:
        """Aktueller BTC Preis"""
        try:
            response = requests.get(
                f"{self.base_url}/products/{self.product}/ticker",
                timeout=10
            )
            response.raise_for_status()
            data = response.json()
            return float(data['price'])
        except Exception as e:
            logger.error(f"Price fetch failed: {e}")
            return 0.0
    
    def get_candles(self, granularity: int = 3600) -> pd.DataFrame:
        """Historische OHLCV Daten"""
        try:
            end = datetime.now(timezone.utc)
            start = end - timedelta(hours=100)
            
            response = requests.get(
                f"{self.base_url}/products/{self.product}/candles",
                params={
                    'start': start.isoformat(),
                    'end': end.isoformat(),
                    'granularity': granularity
                },
                timeout=15
            )
            response.raise_for_status()
            data = response.json()
            
            df = pd.DataFrame(data, columns=['timestamp', 'low', 'high', 'open', 'close', 'volume'])
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
            df = df.sort_values('timestamp')
            return df
        except Exception as e:
            logger.error(f"Candles fetch failed: {e}")
            return pd.DataFrame()
    
    def calculate_indicators(self, df: pd.DataFrame) -> Dict:
        """Technische Indikatoren berechnen"""
        if df.empty or len(df) < 50:
            return {}
        
        # RSI (14 Perioden)
        delta = df['close'].diff()
        gain = (delta.where(delta > 0, 0)).rolling(window=14).mean()
        loss = (-delta.where(delta < 0, 0)).rolling(window=14).mean()
        rs = gain / loss
        rsi = 100 - (100 / (1 + rs))
        current_rsi = rsi.iloc[-1]
        
        # Moving Averages
        ma_20 = df['close'].rolling(window=20).mean().iloc[-1]
        ma_50 = df['close'].rolling(window=50).mean().iloc[-1]
        current_price = df['close'].iloc[-1]
        
        # MACD
        ema_12 = df['close'].ewm(span=12).mean()
        ema_26 = df['close'].ewm(span=26).mean()
        macd = ema_12 - ema_26
        signal_line = macd.ewm(span=9).mean()
        macd_hist = macd - signal_line
        
        # Bollinger Bands
        ma_20_series = df['close'].rolling(window=20).mean()
        std_20 = df['close'].rolling(window=20).std()
        upper_band = ma_20_series + (std_20 * 2)
        lower_band = ma_20_series - (std_20 * 2)
        
        return {
            'price': current_price,
            'rsi': current_rsi,
            'ma_20': ma_20,
            'ma_50': ma_50,
            'macd': macd.iloc[-1],
            'macd_signal': signal_line.iloc[-1],
            'macd_hist': macd_hist.iloc[-1],
            'bb_upper': upper_band.iloc[-1],
            'bb_lower': lower_band.iloc[-1],
            'trend_ma': 'UP' if current_price > ma_20 > ma_50 else 'DOWN' if current_price < ma_20 < ma_50 else 'SIDEWAYS'
        }
    
    def generate_signal(self) -> Dict:
        """Trading Signal aus Indikatoren"""
        df = self.get_candles(granularity=3600)
        
        if df.empty:
            return self._error_signal("No data")
        
        ind = self.calculate_indicators(df)
        if not ind:
            return self._error_signal("Indicator calculation failed")
        
        # Signal-Logik
        score = 0
        reasons = []
        
        # RSI
        if ind['rsi'] > 70:
            score -= 2
            reasons.append(f"RSI overbought ({ind['rsi']:.1f})")
        elif ind['rsi'] < 30:
            score += 2
            reasons.append(f"RSI oversold ({ind['rsi']:.1f})")
        else:
            reasons.append(f"RSI neutral ({ind['rsi']:.1f})")
        
        # Moving Averages
        if ind['trend_ma'] == 'UP':
            score += 1
            reasons.append("MA trend bullish")
        elif ind['trend_ma'] == 'DOWN':
            score -= 1
            reasons.append("MA trend bearish")
        
        # MACD
        if ind['macd_hist'] > 0 and ind['macd'] > 0:
            score += 1
            reasons.append("MACD bullish")
        elif ind['macd_hist'] < 0 and ind['macd'] < 0:
            score -= 1
            reasons.append("MACD bearish")
        
        # Bollinger Bands
        if ind['price'] > ind['bb_upper']:
            score -= 1
            reasons.append("Price above upper BB")
        elif ind['price'] < ind['bb_lower']:
            score += 1
            reasons.append("Price below lower BB")
        
        # Final Signal
        if score >= 2:
            signal = 'LONG'
            confidence = min(0.5 + (score * 0.1), 0.95)
        elif score <= -2:
            signal = 'SHORT'
            confidence = min(0.5 + (abs(score) * 0.1), 0.95)
        else:
            signal = 'NEUTRAL'
            confidence = 0.5
        
        return {
            'signal': signal,
            'confidence': round(confidence, 2),
            'score': score,
            'price': ind['price'],
            'indicators': {
                'rsi': round(ind['rsi'], 2),
                'trend': ind['trend_ma'],
                'macd_hist': round(ind['macd_hist'], 4)
            },
            'reasons': reasons,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'source': 'COINBASE'
        }
    
    def _error_signal(self, reason: str) -> Dict:
        return {
            'signal': 'NEUTRAL',
            'confidence': 0.0,
            'error': reason,
            'timestamp': datetime.now(timezone.utc).isoformat()
        }


if __name__ == "__main__":
    import json
    cb = CoinbaseSignal()
    result = cb.generate_signal()
    print(json.dumps(result, indent=2, default=str))
