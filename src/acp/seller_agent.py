import asyncio
import json
import subprocess
from datetime import datetime, timedelta, timezone
from typing import Dict, Optional
import logging
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class ACPSellerAgent:
    """
    Verkauft unsere Signale über ACP (Agent Commerce Protocol)
    """
    
    def __init__(self, service_name: str = "btc_signals"):
        self.service_name = service_name
        self.price = 0.1  # TAO
        self.currency = "TAO"
        self.registered = False
    
    def _run_acp(self, cmd: list) -> Optional[Dict]:
        """ACP CLI Command ausführen"""
        try:
            full_cmd = ["acp"] + cmd
            result = subprocess.run(
                full_cmd,
                capture_output=True,
                text=True,
                timeout=30
            )
            
            if result.returncode == 0:
                try:
                    return json.loads(result.stdout) if result.stdout.strip() else {"success": True}
                except json.JSONDecodeError:
                    return {"output": result.stdout, "success": True}
            else:
                logger.warning(f"ACP command failed: {result.stderr}")
                return None
                
        except FileNotFoundError:
            logger.warning("ACP CLI not installed - skipping")
            return None
        except Exception as e:
            logger.error(f"ACP error: {e}")
            return None
    
    async def register_service(self) -> bool:
        """Bei ACP als Seller registrieren"""
        result = self._run_acp([
            "seller", "register",
            "--name", self.service_name,
            "--price", str(self.price),
            "--currency", self.currency,
            "--description", "BTC trading signals with 3-source consensus (Coinbase + Bittensor SN8 + Vanta)"
        ])
        
        if result:
            logger.info(f"✅ ACP Service registered: {self.service_name}")
            self.registered = True
            return True
        return False
    
    async def submit_signal(self, signal: Dict) -> bool:
        """Signal als ACP-Angebot einstellen"""
        if not signal:
            return False
        
        offer = {
            "service": self.service_name,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "signal": signal.get("final_signal", "NEUTRAL"),
            "confidence": signal.get("confidence", 0),
            "price": signal.get("price", 0),
            "aligned": signal.get("aligned", False),
            "valid_until": (datetime.now(timezone.utc) + timedelta(minutes=30)).isoformat()
        }
        
        # Speichere als Datei für ACP
        offer_path = f"/tmp/acp_offer_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(offer_path, 'w') as f:
            json.dump(offer, f)
        
        result = self._run_acp([
            "seller", "offer",
            "--file", offer_path
        ])
        
        if result:
            logger.info(f"✅ ACP offer submitted: {signal.get('final_signal')}")
            return True
        
        # Fallback: Log locally
        logger.info(f"📝 Signal logged (ACP not available): {signal.get('final_signal')}")
        return False
    
    async def check_requests(self) -> list:
        """Eingehende Anfragen prüfen"""
        result = self._run_acp(["seller", "inbox"])
        if result and isinstance(result, list):
            return result
        return []
    
    async def fulfill_request(self, request_id: str, signal: Dict) -> bool:
        """Anfrage erfüllen"""
        result = self._run_acp([
            "seller", "fulfill",
            "--request", request_id,
            "--data", json.dumps(signal)
        ])
        return result is not None


# Singleton für einfache Integration
_seller = None

def get_seller() -> ACPSellerAgent:
    global _seller
    if _seller is None:
        _seller = ACPSellerAgent()
    return _seller


if __name__ == "__main__":
    seller = ACPSellerAgent()
    print("✅ ACP Seller Agent ready")
    print(f"   Service: {seller.service_name}")
    print(f"   Price: {seller.price} {seller.currency}")
