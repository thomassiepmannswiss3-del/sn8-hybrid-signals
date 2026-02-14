import subprocess
import json
import os
from typing import Dict, Optional
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class MoltlaunchOnchainClient:
    """
    Moltlaunch Integration via CLI
    Wallet-basiert (EIP-191 Signatures)
    """
    
    def __init__(self, wallet_name: str = "sn8_agent"):
        self.wallet_name = wallet_name
        self.agent_id = None
        self.cli_path = os.path.expanduser("~/moltlaunch-cli/node_modules/.bin/moltlaunch")
    
    def _run_cli(self, cmd: list) -> Dict:
        """CLI Command ausführen"""
        try:
            full_cmd = [self.cli_path] + cmd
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
                logger.error(f"CLI error: {result.stderr}")
                return {"error": result.stderr}
                
        except FileNotFoundError:
            logger.error("Moltlaunch CLI not found")
            return {"error": "CLI not installed"}
        except Exception as e:
            logger.error(f"CLI failed: {e}")
            return {"error": str(e)}
    
    def get_wallet_address(self) -> str:
        """Wallet Adresse holen"""
        result = self._run_cli(["wallet", "show", "--name", self.wallet_name])
        return result.get("address", "")
    
    def create_wallet(self) -> Dict:
        """Neues Wallet erstellen"""
        return self._run_cli(["wallet", "create", "--name", self.wallet_name])
    
    def list_agents(self) -> list:
        """Alle Agents auf Moltlaunch listen"""
        return self._run_cli(["agents", "--json"])
    
    def register_agent(self, name: str, symbol: str, description: str) -> Dict:
        """Neuen Agent registrieren (Token launch)"""
        cmd = [
            "launch",
            "--name", name,
            "--symbol", symbol,
            "--description", description,
            "--wallet", self.wallet_name,
            "--json"
        ]
        
        result = self._run_cli(cmd)
        
        if "agent_id" in result:
            self.agent_id = result["agent_id"]
            logger.info(f"🚀 Agent registered: {self.agent_id}")
        
        return result
    
    def submit_gig(self, task_type: str, price_eth: float, description: str) -> Dict:
        """Gig erstellen (was wir anbieten)"""
        return self._run_cli([
            "gigs", "create",
            "--type", task_type,
            "--price", str(price_eth),
            "--description", description,
            "--wallet", self.wallet_name,
            "--json"
        ])
    
    def complete_task(self, task_id: str, result_data: Dict) -> Dict:
        """Task als erledigt markieren"""
        result_file = f"/tmp/task_{task_id}.json"
        with open(result_file, 'w') as f:
            json.dump(result_data, f)
        
        return self._run_cli([
            "tasks", "complete",
            "--id", task_id,
            "--result", result_file,
            "--wallet", self.wallet_name,
            "--json"
        ])
    
    def get_reviews(self) -> list:
        """Reviews/Reputation anzeigen"""
        if not self.agent_id:
            return []
        return self._run_cli(["agents", self.agent_id, "reviews", "--json"])
    
    def check_cli(self) -> bool:
        """Prüfen ob CLI installiert ist"""
        return os.path.exists(self.cli_path)


if __name__ == "__main__":
    client = MoltlaunchOnchainClient()
    
    if client.check_cli():
        print("✅ Moltlaunch CLI found")
        print("Wallet:", client.get_wallet_address())
    else:
        print("❌ Moltlaunch CLI not installed")
        print("Run: cd ~/moltlaunch-cli && npm install moltlaunch")
