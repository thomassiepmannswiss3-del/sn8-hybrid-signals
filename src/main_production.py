import asyncio
import sys
import os
import json
import yaml
from datetime import datetime, timezone

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'data'))
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'core'))

from data.intelligent_aggregator import IntelligentAggregator
from telegram import Bot
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class ProductionAgent:
    def __init__(self):
        self.aggregator = IntelligentAggregator()
        self.output_dir = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'signals_output')
        os.makedirs(self.output_dir, exist_ok=True)
        
        # Telegram setup
        config_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'config', 'telegram.yaml')
        try:
            with open(config_path, 'r') as f:
                tg_config = yaml.safe_load(f)['telegram']
            self.bot = Bot(token=tg_config['bot_token'])
            self.chat_id = tg_config['chat_id']
            self.min_confidence = tg_config.get('min_confidence', 0.5)
            self.telegram_enabled = True
            logger.info("📱 Telegram enabled")
        except Exception as e:
            logger.warning(f"Telegram not configured: {e}")
            self.telegram_enabled = False
    
    def format_telegram(self, signal: dict) -> str:
        """Kompaktes Telegram-Format"""
        sig = signal['final_signal']
        conf = signal['confidence']
        price = signal.get('price', 0)
        aligned = signal.get('aligned', False)
        
        # Header
        if conf >= 0.7:
            header = f"🚨 STRONG {sig} SIGNAL"
        elif conf >= 0.5:
            header = f"📊 {sig} SIGNAL"
        else:
            header = f"⚪ Market Update"
        
        # Sources compact
        sources = signal.get('sources', {})
        src_lines = []
        for name, data in sources.items():
            emoji = "✅" if data['signal'] == sig else "⚠️"
            src_lines.append(f"{emoji} {name.upper()}: {data['signal']}")
        
        msg = f"""{header}

💰 BTC: ${price:,.2f}
📈 Confidence: {conf:.0%}
🤝 Aligned: {'YES' if aligned else 'NO'}

{chr(10).join(src_lines)}

➡️ {signal.get('recommendation', 'HOLD')}

⏰ {signal.get('timestamp', '')[:16]} UTC
🤖 @Minermonty2_bot"""
        
        return msg
    
    def format_human_readable(self, signal: dict) -> str:
        """Schön formatiertes Signal für Dateien"""
        sig = signal['final_signal']
        conf = signal['confidence']
        price = signal.get('price', 0)
        aligned = signal.get('aligned', False)
        
        if conf >= 0.7:
            header = f"🚨 STRONG {sig} SIGNAL 🚨"
        elif conf >= 0.5:
            header = f"📊 {sig} SIGNAL"
        else:
            header = f"⚪ MARKET UPDATE"
        
        sources_text = ""
        for name, data in signal.get('sources', {}).items():
            emoji = "✅" if data['signal'] == sig else "⚠️"
            sources_text += f"\n  {emoji} {name.upper()}: {data['signal']} ({data.get('confidence', 0):.0%}) [w={data.get('weight', 0):.0%}]"
        
        health = signal.get('health', {})
        health_text = "\n\n🏥 System Health:"
        for src, status in health.items():
            state = status.get('circuit_state', 'UNKNOWN')
            emoji = "🟢" if state == "CLOSED" else "🔴" if state == "OPEN" else "🟡"
            health_text += f"\n  {emoji} {src}: {state}"
        
        rl = signal.get('rl_performance', {})
        rl_text = f"\n\n🧠 RL Performance (24h):"
        rl_text += f"\n  Accuracy: {rl.get('accuracy', 0):.0%}"
        rl_text += f"\n  Signals: {rl.get('total_signals', 0)}"
        
        output = f"""
{'='*50}
{header}
{'='*50}

💰 BTC Price: ${price:,.2f}
{'🟢' if conf > 0.6 else '🟡' if conf > 0.4 else '🔴'} Confidence: {conf:.0%}
🤝 Sources Aligned: {'YES ✅' if aligned else 'NO ⚠️'}

📡 Source Breakdown:{sources_text}

➡️ {signal.get('recommendation', 'HOLD')}
{health_text}
{rl_text}

⏰ {signal.get('timestamp', '')[:19]} UTC
{'='*50}
🤖 SN8 Hybrid Signal Agent v1.0
"""
        return output.strip()
    
    def save_signal(self, signal: dict):
        """Signal in Dateien speichern"""
        json_path = os.path.join(self.output_dir, 'latest_signal.json')
        with open(json_path, 'w') as f:
            json.dump(signal, f, indent=2, default=str)
        
        human_path = os.path.join(self.output_dir, 'latest_human.txt')
        with open(human_path, 'w') as f:
            f.write(self.format_human_readable(signal))
        
        history_path = os.path.join(self.output_dir, 'signal_history.jsonl')
        with open(history_path, 'a') as f:
            f.write(json.dumps(signal, default=str) + '\n')
        
        logger.info(f"📁 Signals saved")
    
    async def send_telegram(self, signal: dict) -> bool:
        """Signal an Telegram senden"""
        if not self.telegram_enabled:
            return False
        
        if signal['confidence'] < self.min_confidence:
            logger.info(f"📱 Skipping Telegram (conf {signal['confidence']:.0%} < {self.min_confidence:.0%})")
            return False
        
        try:
            msg = self.format_telegram(signal)
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=msg,
                disable_web_page_preview=True
            )
            logger.info("📱 Telegram sent!")
            return True
        except Exception as e:
            logger.error(f"📱 Telegram failed: {e}")
            return False
    
    async def run_once(self):
        """Einmaliger Durchlauf"""
        logger.info("="*50)
        logger.info(f"🔄 Signal Generation: {datetime.now(timezone.utc).isoformat()}")
        
        try:
            signal = await self.aggregator.generate_signal()
            
            logger.info(f"📊 Result: {signal['final_signal']} ({signal['confidence']:.0%})")
            logger.info(f"💰 Price: ${signal.get('price', 0):,.2f}")
            
            # Speichern
            self.save_signal(signal)
            
            # Telegram
            await self.send_telegram(signal)
            
            # Console
            print(self.format_human_readable(signal))
            
            return signal
            
        except Exception as e:
            logger.error(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
            return None
    
    async def run_loop(self, interval: int = 1800):
        """Endlos-Loop"""
        logger.info("🚀 SN8 Hybrid Agent - Production Mode")
        logger.info(f"📁 Output: {self.output_dir}")
        logger.info(f"⏱️ Interval: {interval}s")
        logger.info(f"📱 Telegram: {'ON' if self.telegram_enabled else 'OFF'}")
        
        # Startup message
        if self.telegram_enabled:
            try:
                await self.bot.send_message(
                    chat_id=self.chat_id,
                    text="🚀 SN8 Hybrid Agent started!\nSignals every 30 min."
                )
            except:
                pass
        
        while True:
            await self.run_once()
            logger.info(f"⏳ Next signal in {interval}s...")
            await asyncio.sleep(interval)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description='SN8 Hybrid Signal Agent')
    parser.add_argument('--once', action='store_true', help='Single run')
    parser.add_argument('--loop', action='store_true', help='Continuous loop')
    parser.add_argument('--interval', type=int, default=1800, help='Loop interval in seconds')
    args = parser.parse_args()
    
    agent = ProductionAgent()
    
    if args.once:
        asyncio.run(agent.run_once())
    elif args.loop:
        asyncio.run(agent.run_loop(args.interval))
    else:
        print("Usage: python main_production.py --once | --loop [--interval 1800]")
