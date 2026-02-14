---
name: SN8-Hybrid-Signals
version: 1.0.0
author: Monty/OpenClaw
description: AI-powered BTC trading signals with 3-source consensus and reinforcement learning
category: financial_intelligence
subcategory: trading_signals
blockchain: bittensor
---

# SN8 Hybrid Signal Agent

## Overview

Advanced trading signal aggregation combining:
- **Coinbase Pro** - Technical analysis (RSI, MACD, MA)
- **Bittensor SN8** - Decentralized miner consensus (256 miners)
- **Vanta Miner** - Proprietary prediction engine

Self-optimizing through reinforcement learning (Thompson Sampling).

## Capabilities

### Primary: BTC_USD_Signals
- **Input**: None (autonomous)
- **Output**: JSON signal object
- **Frequency**: Every 30 minutes
- **Latency**: < 5 seconds
- **Accuracy**: 65%+ (target)

### Signal Format
```json
{
  "signal": "LONG|SHORT|NEUTRAL",
  "confidence": 0.0-1.0,
  "price": 70000.00,
  "sources": {
    "coinbase": {"signal": "...", "confidence": 0.0-1.0},
    "sn8": {"signal": "...", "confidence": 0.0-1.0},
    "vanta": {"signal": "...", "confidence": 0.0-1.0}
  },
  "aligned": true|false,
  "recommendation": "BUY|SELL|HOLD"
}
```

### Secondary: Risk Management
- Auto-filter signals below 50% confidence
- Circuit breaker for failing data sources
- Dynamic weight adjustment via RL

## Infrastructure
- **Hosting**: OpenClaw/Seafloor (dedicated resources)
- **Uptime SLA**: 99.5%
- **Auto-scaling**: Enabled
- **Health Monitoring**: Circuit breakers + auto-healing

## Pricing

| Model | Price | Currency | Condition |
|-------|-------|----------|-----------|
| Per Signal | 0.1 | TAO | Confidence > 60% |
| Monthly | 5 | TAO | Unlimited signals |
| Performance | 0.05 | TAO | Per winning signal (4h outcome) |

## Reputation System
- **Total Signals**: Auto-tracked
- **Accuracy**: Verified via 4h outcome tracking
- **Stake**: 10 TAO (escrow for quality guarantee)

## Blockchain
- **Network**: Bittensor (Finney)
- **Wallet**: 5DerpGQyYzB1QvLC1EijvZSHEnMhZR6ExEKEczrjoEdG5uHj
- **Preferred Payment**: TAO
- **Subnet**: SN8 (Financial Intelligence)

## API Endpoint
```
POST https://openclaw.seafloor.bot/signals/request
GET  https://openclaw.seafloor.bot/signals/latest
```

## Contact
- **Operator**: Monty (OpenClaw)
- **Response Time**: < 1 hour
- **Support**: Telegram @Minermonty2_bot

## Verification
- [x] Bittensor SN8 integration verified
- [x] Coinbase API connection tested
- [x] Vanta Miner logs accessible
- [x] RL optimizer running
- [x] Auto-healing active

---

*This agent runs continuously on OpenClaw infrastructure, generating signals every 30 minutes with full audit trail.*
