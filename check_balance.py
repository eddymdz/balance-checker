#!/usr/bin/env python3
#
# Copyright 2026 btc-validation contributors
# Licensed under the Apache License, Version 2.0
# http://www.apache.org/licenses/LICENSE-2.0
#
"""
Read-only BTC SegWit wallet balance checker.

Derives SegWit addresses from an extended public key (xpub/ypub/zpub)
and queries the Blockstream Esplora API for balances.
No private keys are used or required.
"""

import argparse
import sys
import time
from pathlib import Path

import requests
from bip_utils import (
    Bip44,
    Bip44Changes,
    Bip44Coins,
    Bip49,
    Bip49Coins,
    Bip84,
    Bip84Coins,
)

ESPLORA_BASE = "https://blockstream.info/api"
SATS_PER_BTC = 100_000_000
REQUEST_DELAY = 0.25  # polite rate-limiting (seconds between API calls)
DEFAULT_GAP_LIMIT = 20


def read_key_from_file(path: str) -> str:
    text = Path(path).read_text().strip()
    for line in text.splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            return line
    raise ValueError(f"No key found in {path}")


def detect_key_type(key: str):
    """Return (bip_class, coin_class, label) based on the key prefix."""
    if key.startswith("zpub") or key.startswith("Zpub"):
        return Bip84, Bip84Coins.BITCOIN, "BIP84 Native SegWit (bc1q…)"
    if key.startswith("ypub") or key.startswith("Ypub"):
        return Bip49, Bip49Coins.BITCOIN, "BIP49 Wrapped SegWit (3…)"
    if key.startswith("xpub"):
        return Bip84, Bip84Coins.BITCOIN, "BIP84 Native SegWit (bc1q…) via xpub"
    raise ValueError(
        f"Unsupported key prefix: {key[:4]}…  "
        "Expected xpub, ypub, or zpub."
    )


def derive_addresses(pub_key: str, bip_class, coin, change: Bip44Changes, count: int):
    """Yield (index, address) pairs for the given chain (receive or change)."""
    acct = bip_class.FromPublicKey(pub_key, coin)
    chain = acct.Change(change)
    for i in range(count):
        addr = chain.AddressIndex(i).PublicKey().ToAddress()
        yield i, addr


def get_address_balance(address: str) -> tuple[int, int, bool]:
    """
    Query Esplora for an address.
    Returns (confirmed_sats, unconfirmed_sats, was_ever_used).
    """
    url = f"{ESPLORA_BASE}/address/{address}"
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    data = resp.json()

    stats = data.get("chain_stats", {})
    mempool = data.get("mempool_stats", {})

    funded = stats.get("funded_txo_sum", 0)
    spent = stats.get("spent_txo_sum", 0)
    confirmed = funded - spent

    mem_funded = mempool.get("funded_txo_sum", 0)
    mem_spent = mempool.get("spent_txo_sum", 0)
    unconfirmed = mem_funded - mem_spent

    tx_count = stats.get("tx_count", 0) + mempool.get("tx_count", 0)
    return confirmed, unconfirmed, tx_count > 0


def scan_chain(pub_key: str, bip_class, coin, change: Bip44Changes, label: str, gap_limit: int):
    """Scan one derivation chain and return totals + address details."""
    total_confirmed = 0
    total_unconfirmed = 0
    addresses_used = []
    consecutive_unused = 0
    index = 0

    acct = bip_class.FromPublicKey(pub_key, coin)
    chain = acct.Change(change)

    print(f"\n{'─' * 60}")
    print(f"  Scanning {label} addresses (gap limit = {gap_limit})")
    print(f"{'─' * 60}")

    while consecutive_unused < gap_limit:
        addr = chain.AddressIndex(index).PublicKey().ToAddress()

        try:
            confirmed, unconfirmed, used = get_address_balance(addr)
        except requests.RequestException as exc:
            print(f"  ⚠  API error at index {index}: {exc}")
            break

        if used:
            consecutive_unused = 0
            total_confirmed += confirmed
            total_unconfirmed += unconfirmed
            balance_btc = confirmed / SATS_PER_BTC
            status = f"{balance_btc:.8f} BTC"
            if unconfirmed:
                status += f" (+{unconfirmed / SATS_PER_BTC:.8f} unconfirmed)"
            print(f"  m/…/{index:<4}  {addr}  {status}")
            addresses_used.append((index, addr, confirmed, unconfirmed))
        else:
            consecutive_unused += 1

        index += 1
        time.sleep(REQUEST_DELAY)

    return total_confirmed, total_unconfirmed, addresses_used


def main():
    parser = argparse.ArgumentParser(
        description="Check BTC SegWit wallet balance from an extended public key (read-only)."
    )
    parser.add_argument(
        "keyfile",
        help="Path to a text file containing the xpub / ypub / zpub key.",
    )
    parser.add_argument(
        "--gap", type=int, default=DEFAULT_GAP_LIMIT,
        help=f"Number of consecutive empty addresses before stopping (default: {DEFAULT_GAP_LIMIT}).",
    )
    args = parser.parse_args()

    gap_limit = args.gap

    try:
        pub_key = read_key_from_file(args.keyfile)
    except (FileNotFoundError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Key loaded   : {pub_key[:12]}…{pub_key[-6:]}")

    try:
        bip_class, coin, type_label = detect_key_type(pub_key)
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        sys.exit(1)

    print(f"Key type     : {type_label}")

    recv_conf, recv_unconf, recv_addrs = scan_chain(
        pub_key, bip_class, coin, Bip44Changes.CHAIN_EXT, "receiving", gap_limit
    )
    chng_conf, chng_unconf, chng_addrs = scan_chain(
        pub_key, bip_class, coin, Bip44Changes.CHAIN_INT, "change", gap_limit
    )

    total_confirmed = recv_conf + chng_conf
    total_unconfirmed = recv_unconf + chng_unconf

    print(f"\n{'━' * 60}")
    print(f"  WALLET SUMMARY")
    print(f"{'━' * 60}")
    print(f"  Addresses used   : {len(recv_addrs)} receiving, {len(chng_addrs)} change")
    print(f"  Confirmed balance: {total_confirmed / SATS_PER_BTC:.8f} BTC  ({total_confirmed:,} sats)")
    if total_unconfirmed:
        print(f"  Unconfirmed      : {total_unconfirmed / SATS_PER_BTC:.8f} BTC  ({total_unconfirmed:,} sats)")
    total = total_confirmed + total_unconfirmed
    print(f"  Total            : {total / SATS_PER_BTC:.8f} BTC  ({total:,} sats)")
    print(f"{'━' * 60}\n")


if __name__ == "__main__":
    main()
