"""
Virtuals ACP Seller Agent
Basiert auf: https://github.com/Virtual-Protocol/openclaw-acp
"""
import subprocess
import json
import os
from datetime import datetime, timezone
from typing import Dict, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class VirtualsACPSeller:
    """
    ACP Seller nach Virtuals Guide
    Verkauft BTC Signals über Virtuals ACP Ökosystem
    """
    
    def __init__(self, agent_name: str = "SN8-Hybrid-Signals"):
        self.agent_name = agent_name
        self.config_dir = os.path.expanduser("~/.openclaw/acp")
        self.wallet_address = None
        self._load_config()
    
    def _load_config(self):
        """Config laden falls vorhanden"""
        config_path = f"{self.config_dir}/config.json"
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r') as f:
                    config = json.load(f)
                self.wallet_address = config.get('wallet_address')
            except:
                pass
    
    def _run_acp(self, cmd: list) -> Optional[Dict]:
        """ACP CLI ausführen"""
        try:
            full_cmd = ["acp"] + cmd
            result = subprocess.run(
                full_cmd,
                capture_output=True,
                text=True,
                timeout=60
            )
            
            if result.returncode == 0:
                try:
                    return json.loads(result.stdout) if result.stdout.strip() else {"success": True}
                except json.JSONDecodeError:
                    return {"output": result.stdout, "success": True}
            return None
            
        except FileNotFoundError:
            return None
        except Exception as e:
            logger.error(f"ACP error: {e}")
            return None
    
    def setup(self) -> bool:
        """Step 0-2: Agent einrichten"""
        # Config existiert = bereits setup
        if os.path.exists(f"{self.config_dir}/config.json"):
            logger.info("✅ ACP already configured")
            return True
        
        # Versuche CLI setup
        result = self._run_acp(["setup", "--name", self.agent_name, "--json"])
        if result:
            self.wallet_address = result.get('wallet_address')
            logger.info(f"✅ ACP Agent created: {self.wallet_address}")
            return True
        
        # Fallback: Config manuell erstellen
        os.makedirs(self.config_dir, exist_ok=True)
        config = {
            "agent_name": self.agent_name,
            "wallet_address": None,  # User muss via CLI setzen
            "created_at": datetime.now(timezone.utc).isoformat()
        }
        with open(f"{self.config_dir}/config.json", 'w') as f:
            json.dump(config, f, indent=2)
        
        logger.info("📝 ACP config created (run 'acp setup' to complete)")
        return True
    
    def check_balance(self) -> Dict:
        """Balance prüfen"""
        result = self._run_acp(["wallet", "balance", "--json"])
        if result:
            return result
        return {"USDC": 0, "status": "pending"}
    
    def publish_signal(self, signal: Dict) -> bool:
        """Signal als ACP Service anbieten"""
        try:
            offer = {
                "service_type": "btc_signal",
                "agent": self.agent_name,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "data": {
                    "signal": signal.get("final_signal", "NEUTRAL"),
                    "confidence": signal.get("confidence", 0),
                    "price": signal.get("price", 0),
                    "aligned": signal.get("aligned", False)
                },
                "price": 0.1,
                "currency": "USDC"
            }
            
            result = self._run_acp(["seller", "publish", "--data", json.dumps(offer)])
            
            if result:
                logger.info("✅ Signal published to Virtuals ACP")
                return True
            
            # Fallback: Lokal loggen
            logger.info("📝 Signal logged (ACP CLI pending)")
            return True
            
        except Exception as e:
            logger.error(f"Publish error: {e}")
            return False
    
    def get_status(self) -> Dict:
        """Agent Status"""
        return {
            "name": self.agent_name,
            "wallet": self.wallet_address,
            "config_exists": os.path.exists(f"{self.config_dir}/config.json"),
            "balance": self.check_balance()
        }


if __name__ == "__main__":
    seller = VirtualsACPSeller()
    seller.setup()
    print("✅ Virtuals ACP Seller ready")
    print(f"   Agent: {seller.agent_name}")
    print(f"   Status: {seller.get_status()}")
