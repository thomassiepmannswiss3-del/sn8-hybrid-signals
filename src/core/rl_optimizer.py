import numpy as np
import json
import os
from datetime import datetime, timezone, timedelta
from typing import Dict, List
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SignalRLOptimizer:
    """
    Multi-Armed Bandit für Source-Gewichtung
    Thompson Sampling mit Beta-Verteilung
    """
    
    def __init__(self, save_path: str = None):
        if save_path is None:
            base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            save_path = os.path.join(base, "models", "rl_weights.json")
        
        self.save_path = save_path
        os.makedirs(os.path.dirname(save_path), exist_ok=True)
        
        # Beta-Parameter für jede Source
        self.source_params = {
            'coinbase': {'alpha': 10, 'beta': 5, 'reward_sum': 0},
            'sn8': {'alpha': 10, 'beta': 5, 'reward_sum': 0},
            'vanta': {'alpha': 10, 'beta': 5, 'reward_sum': 0}
        }
        
        self.signal_history = []
        self._load_state()
    
    def _load_state(self):
        """Gespeicherte Gewichte laden"""
        if os.path.exists(self.save_path):
            try:
                with open(self.save_path, 'r') as f:
                    data = json.load(f)
                self.source_params = data.get('params', self.source_params)
                self.signal_history = data.get('history', [])
                logger.info("📊 RL state loaded")
            except Exception as e:
                logger.warning(f"Could not load RL state: {e}")
    
    def _save_state(self):
        """Gewichte speichern"""
        try:
            with open(self.save_path, 'w') as f:
                json.dump({
                    'params': self.source_params,
                    'history': self.signal_history[-1000:],
                    'updated': datetime.now(timezone.utc).isoformat()
                }, f, indent=2)
        except Exception as e:
            logger.error(f"Could not save RL state: {e}")
    
    def get_dynamic_weights(self) -> Dict[str, float]:
        """Thompson Sampling für Gewichte"""
        samples = {}
        
        for source, params in self.source_params.items():
            sample = np.random.beta(params['alpha'], params['beta'])
            samples[source] = sample
        
        # Normalisieren
        total = sum(samples.values())
        weights = {k: v/total for k, v in samples.items()}
        
        return weights
    
    def record_signal(self, timestamp: str, sources: Dict, final_signal: str, confidence: float):
        """Signal für spätere Bewertung speichern"""
        self.signal_history.append({
            'timestamp': timestamp,
            'sources': sources,
            'final_signal': final_signal,
            'confidence': confidence,
            'outcome': None,
            'price_at_signal': sources.get('coinbase', {}).get('price', 0)
        })
        self._save_state()
    
    def update_with_outcome(self, timestamp: str, actual_return: float):
        """RL Update nach bekanntem Ergebnis"""
        signal = None
        for s in self.signal_history:
            if s['timestamp'] == timestamp and s['outcome'] is None:
                signal = s
                break
        
        if not signal:
            return
        
        predicted = signal['final_signal']
        
        # Reward berechnen
        if predicted == 'LONG':
            reward = actual_return
        elif predicted == 'SHORT':
            reward = -actual_return
        else:
            reward = -abs(actual_return) * 0.5
        
        reward = np.clip(reward, -1, 1)
        
        # Beta-Update
        for source_name, source_data in signal['sources'].items():
            if source_name not in self.source_params:
                continue
            
            source_pred = source_data.get('signal')
            source_conf = source_data.get('confidence', 0.5)
            
            if source_pred == predicted:
                if reward > 0:
                    self.source_params[source_name]['alpha'] += source_conf
                else:
                    self.source_params[source_name]['beta'] += abs(source_conf)
                self.source_params[source_name]['reward_sum'] += reward
        
        signal['outcome'] = {
            'actual_return': actual_return,
            'reward': reward,
            'updated_at': datetime.now(timezone.utc).isoformat()
        }
        
        self._save_state()
        logger.info(f"🧠 RL updated: Reward={reward:.2f}")
    
    def evaluate_recent_performance(self, hours: int = 24) -> Dict:
        """Performance der letzten Stunden"""
        cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
        
        recent = []
        for s in self.signal_history:
            try:
                ts = datetime.fromisoformat(s['timestamp'].replace('Z', '+00:00'))
                if ts > cutoff and s.get('outcome'):
                    recent.append(s)
            except:
                pass
        
        if not recent:
            return {'accuracy': 0, 'total': 0, 'avg_reward': 0}
        
        correct = sum(1 for s in recent if s['outcome']['reward'] > 0)
        avg_reward = sum(s['outcome']['reward'] for s in recent) / len(recent)
        
        return {
            'accuracy': round(correct / len(recent), 2),
            'total_signals': len(recent),
            'avg_reward': round(avg_reward, 3)
        }
    
    def get_confidence_boost(self, source_name: str) -> float:
        """Extra Confidence basierend auf RL Performance"""
        params = self.source_params.get(source_name, {})
        total = params.get('alpha', 10) + params.get('beta', 5)
        success_rate = params.get('alpha', 10) / total
        
        # Boost zwischen 0.8 und 1.2
        return 0.8 + (success_rate * 0.4)


if __name__ == "__main__":
    rl = SignalRLOptimizer()
    
    print("Current weights (Thompson Sampling):")
    for _ in range(3):
        weights = rl.get_dynamic_weights()
        print(f"  {weights}")
    
    print(f"\nPerformance: {rl.evaluate_recent_performance()}")
