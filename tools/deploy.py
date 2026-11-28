"""Pure-Python QDay Aevum Testnet (Chain ID 44005) RPC & EIP-155 deploy helper.

Uses ONLY `requests` and Python stdlib (Keccak-256, secp256k1, RLP, EIP-155 signing).
Never prints private keys or secrets to stdout.
"""

from __future__ import annotations

import argparse
import hashlib
import hmac
import os
import secrets
import sys
import time
from pathlib import Path
from typing import Any, List, Tuple

import requests

RPC_URL = "https://rpc-test.qday.info"
EXPLORER_URL = "https://explorer-test.qday.info"
CHAIN_ID = 44005
TUSD8_ADDRESS = "0x456569838f1d43009A91ebA4263147Afd7233483"

# --- Pure-Python Keccak-256 (Ethereum padding 0x01, NOT NIST SHA3 0x06) ---
_KECCAK_RC = [
    0x0000000000000001, 0x0000000000008082, 0x800000000000808A, 0x8000000080008000,
    0x000000000000808B, 0x0000000080000001, 0x8000000080008081, 0x8000000000008009,
    0x000000000000008A, 0x0000000000000088, 0x0000000080008009, 0x000000008000000A,
    0x000000008000808B, 0x800000000000008B, 0x8000000000008089, 0x8000000000008003,
    0x8000000000008002, 0x8000000000000080, 0x000000000000800A, 0x800000008000000A,
    0x8000000080008081, 0x8000000000008080, 0x0000000080000001, 0x8000000080008008,
]
_KECCAK_ROT = [
    [0, 36, 3, 41, 18],
    [1, 44, 10, 45, 2],
    [62, 6, 43, 15, 61],
    [28, 55, 25, 21, 56],
    [27, 20, 39, 8, 14],
]
_MASK64 = (1 << 64) - 1


def _rot64(x: int, n: int) -> int:
    return ((x << n) | (x >> (64 - n))) & _MASK64 if n else x


def _keccak_f1600(state: List[List[int]]) -> None:
    for rc in _KECCAK_RC:
        c = [state[x][0] ^ state[x][1] ^ state[x][2] ^ state[x][3] ^ state[x][4] for x in range(5)]
        d = [c[(x - 1) % 5] ^ _rot64(c[(x + 1) % 5], 1) for x in range(5)]
        for x in range(5):
            for y in range(5):
                state[x][y] ^= d[x]
        b = [[0] * 5 for _ in range(5)]
        for x in range(5):
            for y in range(5):
                b[y][(2 * x + 3 * y) % 5] = _rot64(state[x][y], _KECCAK_ROT[x][y])
        for x in range(5):
            for y in range(5):
                state[x][y] = b[x][y] ^ ((~b[(x + 1) % 5][y]) & b[(x + 2) % 5][y])
        state[0][0] ^= rc


def keccak256(data: bytes) -> bytes:
    rate = 136  # 1088 bits
    padded = bytearray(data)
    padded.append(0x01)
    while len(padded) % rate != 0:
        padded.append(0x00)
    padded[-1] |= 0x80

    state = [[0] * 5 for _ in range(5)]
    for off in range(0, len(padded), rate):
        block = padded[off : off + rate]
        for i in range(rate // 8):
            lane = int.from_bytes(block[i * 8 : (i + 1) * 8], "little")
            state[i % 5][i // 5] ^= lane
        _keccak_f1600(state)

    out = bytearray()
    for i in range(4):  # 32 bytes
        out.extend(state[i % 5][i // 5].to_bytes(8, "little"))
    return bytes(out)


# --- Pure-Python secp256k1 & RFC6979 ---
_P = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEFFFFFC2F
_N = 0xFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFFEBAAEDCE6AF48A03BBFD25E8CD0364141
_G = (
    0x79BE667EF9DCBBAC55A06295CE870B07029BFCDB2DCE28D959F2815B16F81798,
    0x483ADA7726A3C4655DA4FBFC0E1108A8FD17B448A68554199C47D08FFB10D4B8,
)


def _point_add(p1: Tuple[int, int] | None, p2: Tuple[int, int] | None) -> Tuple[int, int] | None:
    if p1 is None:
        return p2
    if p2 is None:
        return p1
    x1, y1 = p1
    x2, y2 = p2
    if x1 == x2 and (y1 + y2) % _P == 0:
        return None
    if p1 == p2:
        lam = (3 * x1 * x1) * pow(2 * y1, -1, _P) % _P
    else:
        lam = (y2 - y1) * pow(x2 - x1, -1, _P) % _P
    x3 = (lam * lam - x1 - x2) % _P
    y3 = (lam * (x1 - x3) - y1) % _P
    return (x3, y3)


def _scalar_mul(k: int, point: Tuple[int, int] = _G) -> Tuple[int, int]:
    res = None
    addend = point
    while k:
        if k & 1:
            res = _point_add(res, addend)
        addend = _point_add(addend, addend)
        k >>= 1
    assert res is not None
    return res


def privkey_to_address(priv_int: int) -> str:
    px, py = _scalar_mul(priv_int)
    pub_uncompressed = px.to_bytes(32, "big") + py.to_bytes(32, "big")
    addr_bytes = keccak256(pub_uncompressed)[12:]
    return "0x" + addr_bytes.hex()


def _rfc6979_k(priv_int: int, msg_hash: bytes) -> int:
    x_bytes = priv_int.to_bytes(32, "big")
    v = b"\x01" * 32
    k = b"\x00" * 32
    k = hmac.new(k, v + b"\x00" + x_bytes + msg_hash, hashlib.sha256).digest()
    v = hmac.new(k, v, hashlib.sha256).digest()
    k = hmac.new(k, v + b"\x01" + x_bytes + msg_hash, hashlib.sha256).digest()
    v = hmac.new(k, v, hashlib.sha256).digest()
    while True:
        v = hmac.new(k, v, hashlib.sha256).digest()
        cand = int.from_bytes(v, "big")
        if 1 <= cand < _N:
            return cand
        k = hmac.new(k, v + b"\x00", hashlib.sha256).digest()
        v = hmac.new(k, v, hashlib.sha256).digest()


def sign_hash_eip155(msg_hash: bytes, priv_int: int, chain_id: int) -> Tuple[int, int, int]:
    z = int.from_bytes(msg_hash, "big")
    k = _rfc6979_k(priv_int, msg_hash)
    rx, ry = _scalar_mul(k)
    r = rx % _N
    if r == 0:
        raise ValueError("Degenerate signature r=0")
    s = (pow(k, -1, _N) * (z + r * priv_int)) % _N
    if s == 0:
        raise ValueError("Degenerate signature s=0")
    rec_id = ry & 1
    if s > _N // 2:
        s = _N - s
        rec_id ^= 1
    v = chain_id * 2 + 35 + rec_id
    return v, r, s


# --- Pure-Python RLP ---
def _int_to_min_bytes(n: int) -> bytes:
    if n == 0:
        return b""
    return n.to_bytes((n.bit_length() + 7) // 8, "big")


def rlp_encode(item: Any) -> bytes:
    if isinstance(item, int):
        item = _int_to_min_bytes(item)
    if isinstance(item, (bytes, bytearray)):
        b = bytes(item)
        if len(b) == 1 and b[0] < 0x80:
            return b
        if len(b) <= 55:
            return bytes([0x80 + len(b)]) + b
        len_b = _int_to_min_bytes(len(b))
        return bytes([0xB7 + len(len_b)]) + len_b + b
    if isinstance(item, list):
        payload = b"".join(rlp_encode(x) for x in item)
        if len(payload) <= 55:
            return bytes([0xC0 + len(payload)]) + payload
        len_p = _int_to_min_bytes(len(payload))
        return bytes([0xF7 + len(len_p)]) + len_p + payload
    raise TypeError(f"Unsupported RLP type: {type(item)}")


# --- JSON-RPC Client ---
def rpc_call(method: str, params: List[Any], rpc_url: str = RPC_URL) -> Any:
    resp = requests.post(
        rpc_url,
        json={"jsonrpc": "2.0", "id": 1, "method": method, "params": params},
        headers={"Content-Type": "application/json"},
        timeout=20,
    )
    resp.raise_for_status()
    data = resp.json()
    if "error" in data:
        raise RuntimeError(f"RPC error ({method}): {data['error']}")
    return data.get("result")


def cmd_health(rpc_url: str) -> None:
    cid = int(rpc_call("eth_chainId", [], rpc_url), 16)
    bn = int(rpc_call("eth_blockNumber", [], rpc_url), 16)
    gp = int(rpc_call("eth_gasPrice", [], rpc_url), 16)
    code = rpc_call("eth_getCode", [TUSD8_ADDRESS, "latest"], rpc_url)
    dec_hex = rpc_call("eth_call", [{"to": TUSD8_ADDRESS, "data": "0x313ce567"}, "latest"], rpc_url)
    dec = int(dec_hex, 16)
    print(f"RPC: {rpc_url}")
    print(f"Chain ID: {cid} (expected {CHAIN_ID})")
    print(f"Latest Block: {bn}")
    print(f"Gas Price: {gp / 1e9:.4f} Gwei")
    print(f"tUSD8 ({TUSD8_ADDRESS}): deployed={len(code) > 2}, decimals={dec}")


def cmd_balance(addr: str, rpc_url: str) -> None:
    bal_wei = int(rpc_call("eth_getBalance", [addr, "latest"], rpc_url), 16)
    call_data = "0x70a08231" + addr.lower().removeprefix("0x").rjust(64, "0")
    tusd8_raw = int(rpc_call("eth_call", [{"to": TUSD8_ADDRESS, "data": call_data}, "latest"], rpc_url), 16)
    print(f"Address: {addr}")
    print(f"tQDAY balance: {bal_wei / 1e18:.6f} tQDAY")
    print(f"tUSD8 balance: {tusd8_raw / 1e6:.6f} tUSD8")


def cmd_keygen(out_path: Path) -> None:
    if out_path.exists():
        raise SystemExit(f"Refusing to overwrite existing key file: {out_path}")
    priv_bytes = secrets.token_bytes(32)
    priv_int = int.from_bytes(priv_bytes, "big")
    if not (1 <= priv_int < _N):
        raise RuntimeError("Generated scalar out of range; retry.")
    addr = privkey_to_address(priv_int)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(f"AEVUM_PRIVATE_KEY=0x{priv_bytes.hex()}\n", encoding="utf-8")
    # Never print private key to stdout!
    print(f"Generated testnet keypair saved to {out_path} (private key suppressed).")
    print(f"Public Address: {addr}")
    print("Claim free tQDAY + tUSD8 at https://faucet.qday.info/en before deploying.")


def cmd_deploy(bytecode_arg: str, constructor_token_addr: str, rpc_url: str, dry_run: bool) -> None:
    raw_priv = os.environ.get("AEVUM_PRIVATE_KEY", "").strip()
    if not raw_priv:
        raise SystemExit("Set AEVUM_PRIVATE_KEY in environment (never commit or print it).")
    priv_int = int(raw_priv.removeprefix("0x"), 16)
    sender = privkey_to_address(priv_int)

    p = Path(bytecode_arg)
    bc_hex = p.read_text(encoding="utf-8").strip() if p.is_file() else bytecode_arg.strip()
    bc_hex = bc_hex.removeprefix("0x")
    arg_padded = constructor_token_addr.lower().removeprefix("0x").rjust(64, "0")
    init_code = bytes.fromhex(bc_hex + arg_padded)

    nonce = int(rpc_call("eth_getTransactionCount", [sender, "pending"], rpc_url), 16)
    gas_price = int(rpc_call("eth_gasPrice", [], rpc_url), 16)
    gas_est = int(
        rpc_call("eth_estimateGas", [{"from": sender, "data": "0x" + init_code.hex()}], rpc_url),
        16,
    )
    gas_limit = int(gas_est * 1.2)

    unsigned_fields = [nonce, gas_price, gas_limit, b"", 0, init_code, CHAIN_ID, 0, 0]
    sighash = keccak256(rlp_encode(unsigned_fields))
    v, r, s = sign_hash_eip155(sighash, priv_int, CHAIN_ID)
    signed_raw = rlp_encode([nonce, gas_price, gas_limit, b"", 0, init_code, v, r, s])

    print(f"Deployer: {sender}")
    print(f"Nonce: {nonce} | GasPrice: {gas_price} | GasLimit: {gas_limit} | InitCodeBytes: {len(init_code)}")
    if dry_run:
        print(f"Dry-run signed tx hash: 0x{keccak256(signed_raw).hex()}")
        return

    tx_hash = rpc_call("eth_sendRawTransaction", ["0x" + signed_raw.hex()], rpc_url)
    print(f"Broadcasted Tx: {tx_hash}")
    print(f"Explorer: {EXPLORER_URL}/tx/{tx_hash}")
    for _ in range(30):
        receipt = rpc_call("eth_getTransactionReceipt", [tx_hash], rpc_url)
        if receipt is not None:
            status = int(receipt.get("status", "0x0"), 16)
            contract_addr = receipt.get("contractAddress")
            print(f"Confirmed in block {int(receipt['blockNumber'], 16)} | status={status} | contract={contract_addr}")
            return
        time.sleep(2)
    print("Receipt pending; check explorer link above.")


def cmd_selftest(rpc_url: str) -> None:
    assert keccak256(b"").hex() == "c5d2460186f7233c927e7db2dcc703c0e500b653ca82273b7bfad8045d85a470"
    assert keccak256(b"transfer(address,uint256)").hex()[:8] == "a9059cbb"
    assert privkey_to_address(1).lower() == "0x7e5f4552091a69125d5dfcb7b8c2659029395bdf"
    v, r, s = sign_hash_eip155(keccak256(b"aevum-test"), 1, CHAIN_ID)
    assert v in (CHAIN_ID * 2 + 35, CHAIN_ID * 2 + 36) and 1 <= r < _N and 1 <= s <= _N // 2
    print("Crypto self-test PASSED (Keccak-256, secp256k1, EIP-155).")
    cmd_health(rpc_url)


def main() -> None:
    parser = argparse.ArgumentParser(description="QDay Aevum Testnet pure-Python RPC helper")
    parser.add_argument("--rpc", default=RPC_URL)
    sub = parser.add_subparsers(dest="cmd", required=True)
    sub.add_parser("selftest")
    sub.add_parser("health")
    p_bal = sub.add_parser("balance")
    p_bal.add_argument("address")
    p_kg = sub.add_parser("keygen")
    p_kg.add_argument("--out", default=".env.local")
    p_dep = sub.add_parser("deploy")
    p_dep.add_argument("--bytecode", required=True, help="Hex string or path to compiled bytecode file")
    p_dep.add_argument("--token", default=TUSD8_ADDRESS)
    p_dep.add_argument("--dry-run", action="store_true")

    args = parser.parse_args()
    if args.cmd == "selftest":
        cmd_selftest(args.rpc)
    elif args.cmd == "health":
        cmd_health(args.rpc)
    elif args.cmd == "balance":
        cmd_balance(args.address, args.rpc)
    elif args.cmd == "keygen":
        cmd_keygen(Path(args.out))
    elif args.cmd == "deploy":
        cmd_deploy(args.bytecode, args.token, args.rpc, args.dry_run)


if __name__ == "__main__":
    main()
