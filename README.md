# AevumGuardPay — Policy-Guarded tUSD8 Agent & Invoice Payments

> **Built for:** DoraHacks **QDay Aevum Builder Challenge #1**  
> **Network:** QDay Aevum Testnet (`Chain ID: 44005` / `0xABE5`)  
> **Settlement Asset:** `tUSD8` (`0x456569838f1d43009A91ebA4263147Afd7233483`, 6 decimals)  
> **License:** MIT

### Live on testnet

| Item | Value |
|---|---|
| Deployed contract (Aevum 44005) | [`0xD704Fde7b1D3DC4e385BA62756BD9df4B2a5BAE6`](https://explorer-test.qday.info/address/0xD704Fde7b1D3DC4e385BA62756BD9df4B2a5BAE6) |
| Deployment tx | [`0xd30ecb17fd79977c9c0aad157dd9e5463e56d9f862ee0afa1628c312e3dab921`](https://explorer-test.qday.info/tx/0xd30ecb17fd79977c9c0aad157dd9e5463e56d9f862ee0afa1628c312e3dab921) |
| Deployer | `0x7357e5Fe3b1715201AFfE8C0bF0495b6D525E45D` |
| Runtime bytecode | 8,982 bytes · gas used 2,037,207 · block 4,334,157 |
| On-chain sanity check | `token()` → `0x4565…3483` (tUSD8) · `TOKEN_DECIMALS()` → `6` |
| 3-minute demo video | `pending recording` |

---

## 1. Problem & What It Does

Autonomous AI agents and automated B2B invoice bots increasingly execute stablecoin payments, yet giving an agent an uncapped EOA key creates catastrophic blast radius (runaway loops, prompt injection, address spoofing, or duplicate invoice replays).

**AevumGuardPay** delivers a single, end-to-end stablecoin payment rail on **QDay Aevum Testnet** combining four hackathon tracks and safety primitives in one contract (`AevumGuardPay.sol`):

1. **Confirmation of Payee (CoP) Registry (`registerPayee`, `verifyPayee`):** Merchants/vendors bind a human-readable handle (`keccak256("acme.merchant")`) to their verified settlement address so payers and agents fail closed on spoofed recipient addresses.
2. **Least-Privilege Scoped Agent Sessions (`grantAgentSession`):** Owners authorize an agent address with strict on-chain bounds: `maxPerTx`, cumulative `totalBudget`, and `durationSeconds` expiry (`<= 30 days`).
3. **Instant Zero-Cooldown Kill Switch (`revokeAgentSession`):** Owners revoke an agent's spending capability in one transaction; any subsequent `agentPayInvoice` reverts immediately with `SESSION_INACTIVE_OR_REVOKED`.
4. **Idempotent `tUSD8` Settlement (`payInvoice`, `agentPayInvoice`):** Every payment keys `settledInvoices[payer][invoiceId]` to prevent double-charging on retries, protects against reentrancy, and emits verifiable `InvoiceSettled` audit events.

### Architecture

```text
+------------------+       approve(tUSD8)       +----------------------------+
|  Human Owner EOA | -------------------------> |  tUSD8 ERC-20 (6 decimals) |
|                  |                            |  0x4565...3483 (Aevum)     |
+--------+---------+                            +-------------+--------------+
         |                                                    ^
         | grantAgentSession(agent, maxTx, budget, ttl)       |
         | revokeAgentSession(agent)                          | transferFrom()
         v                                                    |
+--------+----------------------------------------------------+--------------+
|                         AevumGuardPay Contract                             |
|  - Payee Registry (handleHash -> address)                                  |
|  - Scoped Agent Budgets (spent <= totalBudget, amount <= maxPerTx, TTL)    |
|  - Idempotency Map (settledInvoices[payer][invoiceId])                     |
+------------------------------------+---------------------------------------+
                                     ^
                                     | agentPayInvoice(payer, invId, payee, ...)
                            +--------+---------+
                            | Autonomous Agent |
                            +------------------+
```

---

## 2. QDay Aevum Testnet Parameters

| Parameter | Value |
|---|---|
| Network Name | `QDay Aevum` |
| Chain ID | `44005` (`0xABE5`) |
| RPC URL | `https://rpc-test.qday.info` |
| WebSocket | `wss://rpc-test.qday.info` |
| Block Explorer | `https://explorer-test.qday.info` |
| Gas Currency | `tQDAY` (18 decimals) |
| Testnet Faucet | `https://faucet.qday.info/en` (or Discord `#faucet` `/faucet`) |
| `tUSD8` Token (6 decimals) | `0x456569838f1d43009A91ebA4263147Afd7233483` |
| `QDayFaucet` Contract | `0xE5074CBbd046AFb491EB8692abD6cF7ECCC6dEE5` |

---

## 3. Exact Deployment Steps (Free on Testnet)

### Step 0 — Fund a Fresh Testnet Wallet (Free)
1. Generate a fresh testnet-only wallet in MetaMask (or via `python -u tools/deploy.py keygen --out .env.local`, which saves the key locally without printing it).
2. Add **QDay Aevum Testnet** (`Chain ID 44005`, RPC `https://rpc-test.qday.info`, symbol `tQDAY`).
3. Visit `https://faucet.qday.info/en` and claim free `tQDAY` (gas) and `tUSD8` (test stablecoin). Verify balances via:
   ```bash
   python -u tools/deploy.py balance <YOUR_PUBLIC_ADDRESS>
   ```

### Option A — Deploy via Remix IDE (Zero Local Toolchain)
1. Open [https://remix.ethereum.org](https://remix.ethereum.org).
2. Create `AevumGuardPay.sol` and paste the contents of `contracts/AevumGuardPay.sol`.
3. In **Solidity Compiler**, select **exactly `0.8.20`**, open **Advanced Configurations** and set **EVM Version = `paris`** (avoids `PUSH0`/`MCOPY` opcodes), enable Optimization (`200` runs), then compile `AevumGuardPay`.
4. In **Deploy & Run Transactions**, set **Environment** to **Injected Provider - MetaMask** (ensure MetaMask is on **QDay Aevum**, Chain ID `44005`).
5. Enter constructor argument `tUsd8Address`:
   `0x456569838f1d43009A91ebA4263147Afd7233483`
6. Click **Deploy** and confirm in MetaMask. Copy the deployed contract address and paste it into the web UI (`Vault Address` field).

### Option B — Deploy via Pure-Python `tools/deploy.py` (`eth_sendRawTransaction`)
If you already have compiled bytecode hex (e.g. copied from Remix -> Compilation Details -> `bytecode.object` into `bytecode.hex`):
```bash
python -u tools/deploy.py health
# Set AEVUM_PRIVATE_KEY in your shell environment (never commit .env.local!)
python -u tools/deploy.py deploy --bytecode bytecode.hex --token 0x456569838f1d43009A91ebA4263147Afd7233483
```

### Option C — Deploy via Foundry
```bash
forge create contracts/AevumGuardPay.sol:AevumGuardPay \
  --rpc-url https://rpc-test.qday.info \
  --private-key $AEVUM_PRIVATE_KEY \
  --constructor-args 0x456569838f1d43009A91ebA4263147Afd7233483 \
  --broadcast
```

### Run the Web Demo Locally (Zero Build Step)
```bash
python -u web/server.py
# Open http://127.0.0.1:8787/ in a browser with MetaMask
```
(Or open `web/index.html` directly in a browser with MetaMask installed.)

---

## 4. 3-Minute Demo Video Script (6 Numbered Screens)

| Screen | Time | What to Show on Screen & Narrate |
|---|---|---|
| **1. Network & Live Telemetry** | `0:00 – 0:30` | Open the AevumGuardPay web UI (`http://127.0.0.1:8787/`). Click **Add / Switch Aevum** and **Connect Wallet**. Point out live Chain ID `44005`, RPC block height, `tQDAY` gas balance, and `tUSD8` (`0x4565...3483`) balance. Paste deployed `AevumGuardPay` address. |
| **2. Confirmation of Payee (CoP)** | `0:30 – 1:00` | In **Screen 2**, register handle `acme.merchant` (`Acme Cloud API`) from the merchant wallet, then run **Verify Payee** against both the real merchant address (CONFIRMED) and a wrong address (MISMATCH) to prove spoofing protection. |
| **3. Approve `tUSD8` & Grant Agent Session** | `1:00 – 1:30` | In **Screen 3**, click **Approve tUSD8** (`10.00 tUSD8`), then call **Grant Agent Session** for a secondary agent EOA with `Max Per Tx = 1.00 tUSD8`, `Total Budget = 5.00 tUSD8`, `TTL = 3600s`. Confirm tx hash on `explorer-test.qday.info`. |
| **4. Scoped Agent Invoice Settlement** | `1:30 – 2:00` | Switch MetaMask to the agent EOA. In **Screen 4**, settle `INV-2026-0001` for `0.50 tUSD8` with `acme.merchant` CoP handle via **Pay as Agent**. Show **Check Remaining** dropping to `4.50 tUSD8` and merchant `tUSD8` balance increasing by `0.50`. |
| **5. Safety Guardrails & Kill Switch** | `2:00 – 2:35` | Demonstrate two fail-closed protections: (a) re-submit `INV-2026-0001` -> UI cleanly shows `INVOICE_ALREADY_SETTLED` revert (idempotency); (b) attempt `2.00 tUSD8` -> reverts `EXCEEDS_MAX_PER_TX`. Switch back to Owner and click **Revoke Agent Session Now**; show subsequent agent spend fails with `SESSION_INACTIVE_OR_REVOKED`. |
| **6. On-Chain Audit Trail & Explorer Proof** | `2:35 – 3:00` | In **Screen 6**, click **Fetch Recent Events** to display live `InvoiceSettled` logs parsed from `rpc-test.qday.info`, click the `tx ↗` link to `explorer-test.qday.info`, and summarize architecture & mainnet path. |

---

## 5. Pre-Submission Checklist
- [ ] Public GitHub repo with MIT `LICENSE` and `.gitignore` (excluding `.env*`, private keys).
- [ ] Deployed `AevumGuardPay` address on Aevum Testnet (`44005`) documented in README.
- [ ] At least 1 real `InvoiceSettled` tx hash on `https://explorer-test.qday.info`.
- [ ] Public login-free 3-minute demo video uploaded (YouTube/Loom/Drive public).
- [ ] Registered & submitted on `https://dorahacks.io/hackathon/qday/detail` before **2026-12-11 08:00 UTC** (`15:00 UTC+7`).
- [ ] Available for live 3–5 min Demo Day video call on **2026-12-15 06:00 UTC** if selected Top 5.
