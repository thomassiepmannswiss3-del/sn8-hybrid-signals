import asyncio
import yaml
import json
import os
from datetime import datetime, timezone
from typing import Dict
import logging

try:
    from telegram import Bot
except ImportError:
    import subprocess
    subprocess.run(["pip", "install", "python-telegram-bot"], check=True)
    from telegram import Bot

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class SignalBot:
    def __init__(self, config_path: str = None):
        if config_path is None:
            base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            config_path = os.path.join(base, "config", "telegram.yaml")
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)['telegram']
        
        self.bot = Bot(token=self.config['bot_token'])
        self.channel_id = self.config['channel_id']
        self.min_confidence = self.config.get('min_confidence', 0.5)
    
    def format_signal(self, signal_data: Dict) -> str:
        """Signal in Telegram-Format"""
        sig = signal_data.get('final_signal', signal_data.get('signal', 'NEUTRAL'))
        conf = signal_data.get('confidence', 0.5)
        
        # Emoji & Action
        if sig == 'LONG':
            emoji = "🟢"
            action = "BUY"
        elif sig == 'SHORT':
            emoji = "🔴"
            action = "SELL"
        else:
            emoji = "⚪"
            action = "HOLD"
        
        # Header basierend auf Confidence
        if conf >= 0.85:
            header = f"{emoji} STRONG {action} SIGNAL {emoji}"
        elif conf >= 0.6:
            header = f"{emoji} {action} SIGNAL"
        else:
            header = f"⚪ MARKET UPDATE"
        
        # Sources formatieren
        sources_text = ""
        for name, data in signal_data.get('sources', {}).items():
            icon = "✅" if data.get('signal') == sig else "⚠️"
            sources_text += f"\n• {icon} {name.upper()}: {data.get('signal', 'N/A')} ({data.get('confidence', 0):.0%})"
        
        price = signal_data.get('price', 0)
        price_str = f"${price:,.2f}" if price else "N/A"
        
        aligned = signal_data.get('sources_aligned', False)
        consensus = "STRONG ✅" if aligned else "MIXED ⚠️"
        
        message = f"""{header}

💰 BTC Price: {price_str}
📊 Confidence: {conf:.0%}
🤝 Consensus: {consensus}
{sources_text}

➡️ {emoji} {action} ({conf:.0%})

⏰ {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M')} UTC

---
🤖 SN8 Hybrid Agent
📡 Coinbase + SN8 Miners"""
        
        return message
    
    async def post_signal(self, signal_data: Dict) -> bool:
        """Signal posten"""
        conf = signal_data.get('confidence', 0)
        
        if conf < self.min_confidence:
            logger.info(f"Confidence {conf:.0%} < {self.min_confidence:.0%}, skipping")
            return False
        
        message = self.format_signal(signal_data)
        
        try:
            await self.bot.send_message(
                chat_id=self.channel_id,
                text=message,
                disable_web_page_preview=True
            )
            logger.info(f"✅ Signal posted: {signal_data.get('final_signal', signal_data.get('signal'))}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to post: {e}")
            return False
    
    async def send_alert(self, text: str):
        """Admin Alert"""
        admin = self.config.get('admin_chat')
        if admin:
            try:
                await self.bot.send_message(
                    chat_id=admin,
                    text=f"🚨 Admin Alert\n\n{text}"
                )
            except Exception as e:
                logger.error(f"Failed to send alert: {e}")


if __name__ == "__main__":
    # Test
    bot = SignalBot()
    
    test_signal = {
        'final_signal': 'SHORT',
        'confidence': 0.92,
        'price': 70164.72,
        'sources_aligned': True,
        'sources': {
            'coinbase': {'signal': 'SHORT', 'confidence': 0.65},
            'sn8': {'signal': 'SHORT', 'confidence': 0.95}
        }
    }
    
    print("Sending test signal...")
    asyncio.run(bot.post_signal(test_signal))
    print("Done!")
