import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import Dict, Optional, Callable
import json

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AutoHealingSystem:
    def __init__(self, max_retries: int = 3, backoff_base: float = 2.0):
        self.max_retries = max_retries
        self.backoff_base = backoff_base
        self.failure_counts = {}
        self.last_success = {}
        self.circuit_breakers = {}
        self.health_history = []
    
    async def execute_with_healing(self, source_name: str, func: Callable, 
                                    fallback: Optional[Callable] = None) -> Optional[Dict]:
        """Führt Funktion mit Retry-Logik aus"""
        
        # Circuit Breaker prüfen
        if self._is_circuit_open(source_name):
            logger.warning(f"🔴 Circuit OPEN for {source_name}, using fallback")
            if fallback:
                result = fallback()
                if asyncio.iscoroutine(result):
                    return await result
                return result
            return self._generate_degraded_signal(source_name)
        
        for attempt in range(self.max_retries):
            try:
                result = func()
                if asyncio.iscoroutine(result):
                    result = await result
                
                if result and result.get('signal') != 'ERROR':
                    self._record_success(source_name)
                    return result
                    
            except Exception as e:
                wait_time = self.backoff_base ** attempt
                logger.warning(f"⚠️ {source_name} failed (attempt {attempt+1}): {e}")
                
                if attempt < self.max_retries - 1:
                    logger.info(f"⏳ Retrying in {wait_time}s...")
                    await asyncio.sleep(wait_time)
        
        # Alle Retries failed
        self._record_failure(source_name)
        
        if fallback:
            logger.info(f"🔄 Using fallback for {source_name}")
            result = fallback()
            if asyncio.iscoroutine(result):
                return await result
            return result
        
        return self._generate_degraded_signal(source_name)
    
    def _is_circuit_open(self, source_name: str) -> bool:
        """Prüft ob Circuit Breaker offen ist"""
        if source_name not in self.circuit_breakers:
            return False
        
        cb = self.circuit_breakers[source_name]
        if cb['state'] == 'OPEN':
            # Cooldown prüfen (5 min)
            if datetime.now(timezone.utc) - cb['opened_at'] > timedelta(minutes=5):
                cb['state'] = 'HALF_OPEN'
                logger.info(f"🟡 Circuit HALF_OPEN for {source_name}")
                return False
            return True
        return False
    
    def _record_success(self, source_name: str):
        """Erfolg protokollieren"""
        self.last_success[source_name] = datetime.now(timezone.utc)
        self.failure_counts[source_name] = 0
        
        if source_name in self.circuit_breakers:
            self.circuit_breakers[source_name] = {'state': 'CLOSED'}
        
        self.health_history.append({
            'time': datetime.now(timezone.utc).isoformat(),
            'source': source_name,
            'status': 'SUCCESS'
        })
    
    def _record_failure(self, source_name: str):
        """Fehler protokollieren"""
        self.failure_counts[source_name] = self.failure_counts.get(source_name, 0) + 1
        
        # Circuit Breaker öffnen bei 3 Fehlern
        if self.failure_counts[source_name] >= 3:
            self.circuit_breakers[source_name] = {
                'state': 'OPEN',
                'opened_at': datetime.now(timezone.utc)
            }
            logger.error(f"🔴 Circuit OPEN for {source_name}")
        
        self.health_history.append({
            'time': datetime.now(timezone.utc).isoformat(),
            'source': source_name,
            'status': 'FAILURE'
        })
    
    def _generate_degraded_signal(self, source_name: str) -> Dict:
        """Degradiertes Signal bei Totalausfall"""
        return {
            'signal': 'NEUTRAL',
            'confidence': 0.3,
            'source': source_name,
            'status': 'DEGRADED',
            'reason': 'Source unavailable',
            'timestamp': datetime.now(timezone.utc).isoformat()
        }
    
    def get_health_report(self) -> Dict:
        """Gesundheitsstatus aller Sources"""
        report = {}
        for source in ['coinbase', 'sn8', 'vanta']:
            last = self.last_success.get(source)
            report[source] = {
                'failures': self.failure_counts.get(source, 0),
                'circuit_state': self.circuit_breakers.get(source, {}).get('state', 'CLOSED'),
                'last_success': last.isoformat() if last else 'Never'
            }
        return report


if __name__ == "__main__":
    healing = AutoHealingSystem()
    print(json.dumps(healing.get_health_report(), indent=2))
