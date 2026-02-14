import requests
import json
import yaml
from typing import Dict, List, Optional
from datetime import datetime, timezone
import logging
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sn8_fetcher_fixed import SN8SignalFetcher

logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(name)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

class FullSignalAggregator:
    def __init__(self, config_path: str = None):
        if config_path is None:
            # Find config relative to this file
            base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            config_path = os.path.join(base, "config", "apis.yaml")
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)
        
        self.sn8_fetcher = SN8SignalFetcher()
        self.signals = {}
        self.errors = []
    
    def fetch_all(self) -> Dict:
        """Alle Datenquellen abfragen"""
        self.signals = {}
        self.errors = []
        
        # 1. SN8 (lokal, immer verfügbar)
        if self.config['sn8']['enabled']:
            try:
                sn8_data = self.sn8_fetcher.generate_signal(top_n=20)
                self.signals['sn8'] = {
                    'signal': sn8_data['signal'],
                    'confidence': sn8_data['confidence'],
                    'raw': sn8_data,
                    'weight': self.config['sn8']['weight']
                }
                logger.info(f"✅ SN8: {sn8_data['signal']} ({sn8_data['confidence']:.2f})")
            except Exception as e:
                self.errors.append(f"SN8: {str(e)}")
                logger.error(f"❌ SN8 failed: {e}")
        
        # 2. xAI/Grok Sentiment
        if self.config['xai']['enabled']:
            self._fetch_xai()
        
        # 3. CrunchDAO
        if self.config['crunchdao']['enabled']:
            self._fetch_crunchdao()
        
        # 4. Apify (On-Chain + Social) - skip for now, takes too long
        # if self.config['apify']['enabled']:
        #     self._fetch_apify()
        
        return self._aggregate()
    
    def _fetch_xai(self):
        """xAI Grok-2 Sentiment Analyse"""
        try:
            headers = {
                "Authorization": f"Bearer {self.config['xai']['api_key']}",
                "Content-Type": "application/json"
            }
            
            prompt = """Analyze current Bitcoin (BTC/USD) market conditions based on recent trends.
Consider: price momentum, market sentiment, macro factors.
Return JSON only: {"sentiment": "BULLISH" or "BEARISH" or "NEUTRAL", "confidence": 0.0-1.0, "key_factors": ["factor1", "factor2"]}"""
            
            payload = {
                "model": self.config['xai']['model'],
                "messages": [
                    {"role": "system", "content": "You are a crypto market analyst. Be concise. Return only valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                "temperature": 0.3
            }
            
            response = requests.post(
                "https://api.x.ai/v1/chat/completions",
                headers=headers,
                json=payload,
                timeout=30
            )
            response.raise_for_status()
            result = response.json()
            
            content_str = result['choices'][0]['message']['content']
            # Parse JSON from response
            content = json.loads(content_str)
            
            signal_map = {'BULLISH': 'LONG', 'BEARISH': 'SHORT', 'NEUTRAL': 'NEUTRAL'}
            
            self.signals['xai'] = {
                'signal': signal_map.get(content.get('sentiment', 'NEUTRAL'), 'NEUTRAL'),
                'confidence': content.get('confidence', 0.5),
                'factors': content.get('key_factors', []),
                'weight': self.config['xai']['weight']
            }
            logger.info(f"✅ xAI: {content.get('sentiment')} → {self.signals['xai']['signal']}")
            
        except Exception as e:
            self.errors.append(f"xAI: {str(e)}")
            logger.error(f"❌ xAI failed: {e}")
    
    def _fetch_crunchdao(self):
        """CrunchDAO Crowd Intelligence"""
        try:
            headers = {"Authorization": f"Bearer {self.config['crunchdao']['api_key']}"}
            
            # Try their API
            response = requests.get(
                "https://api.crunchdao.com/v1/predictions/latest",
                headers=headers,
                timeout=30
            )
            
            if response.status_code == 200:
                data = response.json()
                prediction = float(data.get('prediction', 0))
                
                if prediction > 0.3:
                    signal, conf = 'LONG', min(prediction, 1.0)
                elif prediction < -0.3:
                    signal, conf = 'SHORT', min(abs(prediction), 1.0)
                else:
                    signal, conf = 'NEUTRAL', 0.5
                
                self.signals['crunchdao'] = {
                    'signal': signal,
                    'confidence': conf,
                    'raw_prediction': prediction,
                    'weight': self.config['crunchdao']['weight']
                }
                logger.info(f"✅ CrunchDAO: {signal} ({conf:.2f})")
            else:
                raise Exception(f"Status {response.status_code}: {response.text[:100]}")
                
        except Exception as e:
            self.errors.append(f"CrunchDAO: {str(e)}")
            logger.error(f"❌ CrunchDAO failed: {e}")
    
    def _aggregate(self) -> Dict:
        """Gewichtetes Signal aggregieren"""
        valid_signals = {k: v for k, v in self.signals.items() if v is not None}
        
        if len(valid_signals) < self.config['consensus']['min_sources']:
            return {
                'final_signal': 'NEUTRAL',
                'confidence': 0.0,
                'reason': f'Only {len(valid_signals)} sources available (min: {self.config["consensus"]["min_sources"]})',
                'available_sources': list(valid_signals.keys()),
                'errors': self.errors,
                'timestamp': datetime.now(timezone.utc).isoformat()
            }
        
        # Gewichtete Abstimmung
        long_score = 0
        short_score = 0
        total_weight = 0
        
        for source, data in valid_signals.items():
            weight = data['weight']
            conf = data['confidence']
            total_weight += weight
            
            if data['signal'] == 'LONG':
                long_score += weight * conf
            elif data['signal'] == 'SHORT':
                short_score += weight * conf
        
        if total_weight == 0:
            return self._neutral_result(valid_signals, "Zero total weight")
        
        long_ratio = long_score / total_weight
        short_ratio = short_score / total_weight
        
        # Alignment Check
        all_long = all(s['signal'] == 'LONG' for s in valid_signals.values())
        all_short = all(s['signal'] == 'SHORT' for s in valid_signals.values())
        all_aligned = all_long or all_short
        
        # Final Signal
        threshold = self.config['consensus']['threshold']
        
        if long_ratio > threshold and long_ratio > short_ratio:
            final_signal = 'LONG'
            confidence = long_ratio
            if all_aligned:
                confidence = min(confidence * self.config['consensus']['confidence_boost_aligned'], 1.0)
        elif short_ratio > threshold and short_ratio > long_ratio:
            final_signal = 'SHORT'
            confidence = short_ratio
            if all_aligned:
                confidence = min(confidence * self.config['consensus']['confidence_boost_aligned'], 1.0)
        else:
            final_signal = 'NEUTRAL'
            confidence = max(long_ratio, short_ratio)
        
        return {
            'final_signal': final_signal,
            'confidence': round(confidence, 2),
            'long_ratio': round(long_ratio, 2),
            'short_ratio': round(short_ratio, 2),
            'sources_aligned': all_aligned,
            'sources_count': len(valid_signals),
            'sources': {k: {
                'signal': v['signal'],
                'confidence': round(v['confidence'], 2),
                'weight': v['weight']
            } for k, v in valid_signals.items()},
            'errors': self.errors if self.errors else None,
            'timestamp': datetime.now(timezone.utc).isoformat(),
            'recommendation': self._get_recommendation(final_signal, confidence)
        }
    
    def _neutral_result(self, sources: Dict, reason: str) -> Dict:
        return {
            'final_signal': 'NEUTRAL',
            'confidence': 0.5,
            'reason': reason,
            'available_sources': list(sources.keys()),
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
    
    def _get_recommendation(self, signal: str, confidence: float) -> str:
        if confidence < 0.5:
            return "⏳ WAIT - Low confidence"
        elif signal == "LONG":
            return f"🟢 BUY (Confidence: {confidence:.0%})"
        elif signal == "SHORT":
            return f"🔴 SELL (Confidence: {confidence:.0%})"
        return "⚪ HOLD - No clear direction"


if __name__ == "__main__":
    agg = FullSignalAggregator()
    result = agg.fetch_all()
    
    print("\n" + "="*50)
    print(json.dumps(result, indent=2))
    print("="*50)
