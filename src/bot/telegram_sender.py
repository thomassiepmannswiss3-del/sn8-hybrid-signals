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

class TelegramSender:
    def __init__(self, config_path: str = None):
        if config_path is None:
            base = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
            config_path = os.path.join(base, "config", "telegram.yaml")
        
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)['telegram']
        
        self.bot = Bot(token=self.config['bot_token'])
        self.chat_id = self.config['chat_id']
        self.channel_id = self.config.get('channel_id') or self.chat_id
    
    def format_message(self, signal: Dict) -> str:
        """Signal in schönes Telegram-Format"""
        sig = signal['final_signal']
        conf = signal['confidence']
        price = signal.get('price', 0)
        
        # Header
        if conf >= 0.8:
            header = f"🚨 STRONG {sig} SIGNAL 🚨"
        elif conf >= 0.6:
            header = f"📊 {sig} SIGNAL"
        else:
            header = f"⚪ MARKET UPDATE"
        
        price_line = f"💰 BTC: ${price:,.2f}" if price else "💰 BTC: N/A"
        
        conf_emoji = "🟢" if conf > 0.7 else "🟡" if conf > 0.5 else "🔴"
        
        # Sources
        sources_text = "\n📡 Sources:"
        for name, data in signal.get('sources', {}).items():
            emoji = "✅" if data['signal'] == sig else "⚠️"
            sources_text += f"\n  {emoji} {name.upper()}: {data['signal']} ({data.get('confidence', 0):.0%})"
        
        # Indikatoren
        indicators = signal.get('sources', {}).get('coinbase', {}).get('indicators', {})
        ind_text = ""
        if indicators and self.config.get('include_indicators'):
            ind_text = "\n\n📈 Indicators:"
            if 'rsi' in indicators:
                ind_text += f"\n  RSI: {indicators['rsi']}"
            if 'trend' in indicators:
                ind_text += f"\n  Trend: {indicators['trend']}"
        
        # Action
        action = signal.get('recommendation', 'HOLD')
        
        message = f"""{header}

{price_line}
{conf_emoji} Confidence: {conf:.0%}
🤝 Aligned: {'YES ✅' if signal.get('aligned') else 'NO ⚠️'}
{sources_text}{ind_text}

➡️ {action}

⏰ {signal.get('timestamp', datetime.now(timezone.utc).isoformat())[:19]} UTC

---
🤖 SN8 Hybrid Agent"""
        
        return message
    
    async def send_signal(self, signal: Dict) -> bool:
        """Signal senden"""
        if signal['confidence'] < self.config['min_confidence']:
            logger.info(f"Confidence {signal['confidence']:.0%} < {self.config['min_confidence']:.0%}, skipping")
            return False
        
        message = self.format_message(signal)
        
        try:
            await self.bot.send_message(
                chat_id=self.chat_id,
                text=message,
                disable_web_page_preview=True
            )
            logger.info(f"✅ Signal sent: {signal['final_signal']}")
            return True
        except Exception as e:
            logger.error(f"❌ Failed to send: {e}")
            return False
    
    async def test_message(self):
        """Test-Nachricht"""
        try:
            await self.bot.send_message(
                chat_id=self.chat_id,
                text="🤖 SN8 Hybrid Agent started!\nReady to send signals."
            )
            return True
        except Exception as e:
            logger.error(f"Test message failed: {e}")
            return False


if __name__ == "__main__":
    sender = TelegramSender()
    
    test_signal = {
        'final_signal': 'SHORT',
        'confidence': 0.92,
        'price': 70164.72,
        'aligned': True,
        'sources': {
            'coinbase': {
                'signal': 'SHORT',
                'confidence': 0.65,
                'indicators': {'rsi': 65.0, 'trend': 'DOWN'}
            },
            'sn8': {
                'signal': 'SHORT',
                'confidence': 0.95,
                'top_miners': [
                    {'uid': 123, 'score': 0.85},
                    {'uid': 45, 'score': 0.72}
                ]
            }
        },
        'recommendation': '🔴 SELL (92%)',
        'timestamp': datetime.now(timezone.utc).isoformat()
    }
    
    asyncio.run(sender.send_signal(test_signal))
