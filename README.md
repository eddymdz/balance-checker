# BTC SegWit Wallet Balance Checker

A read-only command-line tool that checks the balance of a Bitcoin SegWit wallet
using only an **extended public key** (xpub / ypub / zpub).

No private keys are ever used, loaded, or required -- your funds stay safe.

---

## Table of Contents

- [How It Works](#how-it-works)
- [Supported Key Types](#supported-key-types)
- [Quick Start with Docker (recommended)](#quick-start-with-docker-recommended)
- [Quick Start without Docker](#quick-start-without-docker)
- [Options](#options)
- [Example Output](#example-output)
- [Security Notes](#security-notes)

---

## How It Works

```
 ┌──────────────┐      derive       ┌──────────────────┐
 │  xpub / zpub │  ───────────────> │  SegWit addresses │
 │  (from file) │   BIP84 / BIP49  │  (receive+change) │
 └──────────────┘                   └────────┬─────────┘
                                             │ query each address
                                             v
                                    ┌──────────────────┐
                                    │  Blockstream API  │
                                    │  (Esplora, public)│
                                    └────────┬─────────┘
                                             │
                                             v
                                    ┌──────────────────┐
                                    │  Balance summary  │
                                    │  BTC + satoshis   │
                                    └──────────────────┘
```

1. **Reads** the extended public key from a plain-text file you provide.
2. **Derives** both the receiving (external) and change (internal) address
   chains following the correct BIP standard for the key type.
3. **Queries** the [Blockstream Esplora](https://github.com/Blockstream/esplora)
   public API for each derived address.
4. **Stops** scanning a chain after a configurable number of consecutive
   unused addresses (the "gap limit", default 20).
5. **Prints** every address that has ever seen a transaction, its current
   balance, and a final wallet summary.

---

## Supported Key Types

| Prefix | BIP Standard | Address Format           | Example Address Prefix |
|--------|-------------|--------------------------|------------------------|
| `zpub` | BIP-84      | Native SegWit            | `bc1q…`                |
| `ypub` | BIP-49      | Wrapped SegWit (P2SH)    | `3…`                   |
| `xpub` | BIP-84      | Native SegWit (fallback) | `bc1q…`                |

> You can get your extended public key from most wallet software (Ledger Live,
> Trezor Suite, Electrum, Sparrow, BlueWallet, etc.) -- look for "Show xPub"
> or "Account public key" in the wallet settings.

---

## Quick Start with Docker (recommended)

The Docker setup means you don't need Python or any dependencies installed on
your machine -- just Docker.

### 1. Create your key file

```bash
mkdir -p keys
echo "zpub6rFR7y4Q2AijB...your_key_here" > keys/my_key.txt
```

The `keys/` directory is mounted read-only into the container. You can name the
file anything you like.

### 2. Run with docker compose

```bash
docker compose run --rm btc-checker /keys/my_key.txt
```

To change the gap limit:

```bash
docker compose run --rm btc-checker /keys/my_key.txt --gap 30
```

### Alternative: run with plain Docker

```bash
# Build the image
docker build -t btc-checker .

# Run (mount your key file read-only)
docker run --rm -v "$(pwd)/keys:/keys:ro" btc-checker /keys/my_key.txt
```

---

## Quick Start without Docker

### Prerequisites

- Python 3.10+

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Create your key file

```bash
echo "zpub6rFR7y4Q2AijB...your_key_here" > my_key.txt
```

### 3. Run

```bash
python check_balance.py my_key.txt
```

---

## Options

| Flag        | Description                                          | Default |
|-------------|------------------------------------------------------|---------|
| `keyfile`   | Path to a text file containing the xpub/ypub/zpub   | *(required)* |
| `--gap N`   | Consecutive empty addresses before stopping a scan   | `20`    |

The gap limit controls how many unused addresses the scanner walks past before
deciding there are no more used addresses on that chain. The Bitcoin standard
recommends 20. Increase it if your wallet software uses a larger gap.

---

## Example Output

```
Key loaded   : zpub6rFR7y4Q…abc123
Key type     : BIP84 Native SegWit (bc1q…)

────────────────────────────────────────────────────────────
  Scanning receiving addresses (gap limit = 20)
────────────────────────────────────────────────────────────
  m/…/0     bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh  0.00150000 BTC
  m/…/1     bc1qw508d6qejxtdg4y5r3zarvary0c5xw7kv8f3t4  0.00020000 BTC

────────────────────────────────────────────────────────────
  Scanning change addresses (gap limit = 20)
────────────────────────────────────────────────────────────

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  WALLET SUMMARY
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Addresses used   : 2 receiving, 0 change
  Confirmed balance: 0.00170000 BTC  (170,000 sats)
  Total            : 0.00170000 BTC  (170,000 sats)
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
```

---

## Security Notes

- **Read-only by design.** The script only uses an extended *public* key. It
  cannot sign transactions or move funds.
- **No API keys needed.** It queries the public Blockstream Esplora API, which
  requires no registration or tokens.
- **Key file is mounted read-only** when using Docker (`-v …:ro`), so the
  container cannot modify it.
- **Your xpub is privacy-sensitive.** Anyone with your xpub can see all your
  addresses and balances (but cannot spend). Keep the key file private and do
  not commit it to version control.
- The `keys/` directory is listed in `.dockerignore` to prevent accidental
  inclusion in Docker images.

---

## License

This project is licensed under the [Apache License 2.0](LICENSE).
