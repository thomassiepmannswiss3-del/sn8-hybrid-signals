import asyncio
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from data.production_aggregator import ProductionAggregator
from bot.telegram_sender import TelegramSender
import logging
from datetime import datetime, timezone

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

class SignalAgent:
    def __init__(self):
        self.aggregator = ProductionAggregator()
        self.telegram = TelegramSender()
    
    async def run_once(self):
        """Ein Durchlauf"""
        logger.info("="*50)
        logger.info(f"🔄 New cycle: {datetime.now(timezone.utc)}")
        
        try:
            # Signal generieren
            signal = self.aggregator.generate_signal()
            logger.info(f"Generated: {signal['final_signal']} ({signal['confidence']:.0%})")
            
            # An Telegram senden
            success = await self.telegram.send_signal(signal)
            
            if success:
                logger.info("✅ Cycle complete")
            else:
                logger.warning("⚠️ Signal not sent (low confidence or error)")
                
        except Exception as e:
            logger.error(f"❌ Error: {e}")
            import traceback
            traceback.print_exc()
    
    async def run_loop(self, interval: int = 3600):
        """Endlos-Loop"""
        logger.info("🚀 SN8 Hybrid Agent started")
        await self.telegram.test_message()
        
        while True:
            await self.run_once()
            logger.info(f"⏳ Sleeping {interval}s...")
            await asyncio.sleep(interval)


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser()
    parser.add_argument('--once', action='store_true', help='Single run')
    parser.add_argument('--loop', action='store_true', help='Continuous')
    args = parser.parse_args()
    
    agent = SignalAgent()
    
    if args.once:
        asyncio.run(agent.run_once())
    elif args.loop:
        asyncio.run(agent.run_loop())
    else:
        print("Usage: python main.py --once | --loop")
