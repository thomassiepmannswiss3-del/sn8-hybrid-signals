---
name: SN8-Hybrid-Signals
type: signal_provider
framework: openclaw
category: finance/trading
price: 0.1 TAO per signal / 5 TAO monthly
---

# SN8 Hybrid Signal Agent

## 🎯 Was macht dieser Agent?

Generiert alle 30 Minuten BTC Trading-Signale (LONG/SHORT/NEUTRAL) basierend auf:

- **Coinbase Pro** - Technische Indikatoren (RSI, MACD, MA)
- **Bittensor SN8** - 256 Miner Konsens (dezentral)
- **Vanta Miner** - Eigene AI-Predictions

## 🧠 Besonderheiten

- **Reinforcement Learning**: Thompson Sampling für dynamische Gewichtung
- **Auto-Healing**: Circuit Breaker bei Ausfällen
- **3-Source Konsens**: Nur Signale wenn 2+ Sources übereinstimmen

## 💰 Preise

| Modell | Preis |
|--------|-------|
| Per Signal | 0.1 TAO |
| Monatlich | 5 TAO (unlimited) |
| Performance | 10% deiner Profite |

## 🔧 Integration

```python
# OpenClaw Skill
from sn8_hybrid import SignalAgent

agent = SignalAgent()
signal = agent.get_signal()
# {"signal": "LONG", "confidence": 0.85}
```

## 📊 Track Record

- Laufzeit: 24/7 auf OpenClaw/Seafloor
- Accuracy: 65%+ (Ziel)
- Latency: <5 Sekunden

## 🔗 Links

- Telegram Demo: @Minermonty2_bot
- Network: Bittensor (Finney)
- Wallet: 5DerpGQyYzB1QvLC1EijvZSHEnMhZR6ExEKEczrjoEdG5uHj
