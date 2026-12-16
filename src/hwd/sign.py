"""Signatures: a person vouches for a phase with an SSH key (`ssh-keygen -Y sign`).

The key lives in a file protected by a passphrase, and the passphrase is asked every time: `hwd`
calls `ssh-keygen` with the private key file and without `ssh-agent`, and refuses a key that has no
passphrase. What is signed is a small statement (JSON, sorted keys) that names the dossier, the
phase and the digest of what is vouched for; it is stored next to the signature, so anyone with
`ssh-keygen` can check it again.
"""

from __future__ import annotations

import base64
import binascii
import copy
import hashlib
import json
import os
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import yaml

NAMESPACE = "hwd"
PEOPLE_KIND = "hwd-people"
AUTHOR_KIND = "hwd-author"
REVIEW_KIND = "hwd-review"
DEFAULT_KEY = Path("~/.ssh/hwd_ed25519")


class SignError(Exception):
    pass


class _NoAliases(yaml.SafeDumper):
    def ignore_aliases(self, data: Any) -> bool:
        return True


def _str(dumper: yaml.SafeDumper, value: str) -> yaml.Node:
    style = "|" if "\n" in value else None  # signatures stay readable as the block ssh-keygen wrote
    return dumper.represent_scalar("tag:yaml.org,2002:str", value, style=style)


_NoAliases.add_representer(str, _str)


def dump(data: Any) -> str:
    """YAML without anchors or aliases: a signed copy must never be a reference to the data next to it."""
    return yaml.dump(data, Dumper=_NoAliases, sort_keys=False, allow_unicode=True, width=100)


# ---- local configuration ------------------------------------------------------
def config_dir() -> Path:
    base = os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")
    return Path(base) / "hwd"


def load_config() -> dict:
    path = config_dir() / "config.yaml"
    if not path.exists():
        return {}
    data = yaml.safe_load(path.read_text(encoding="utf-8"))
    return data if isinstance(data, dict) else {}


def save_config(cfg: dict) -> Path:
    path = config_dir() / "config.yaml"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# hwd: settings of this person on this machine.\n" + yaml.safe_dump(cfg, sort_keys=False),
                    encoding="utf-8")
    return path


def signing_key() -> Path | None:
    """The private key this person signs with: HWD_SIGNING_KEY, else `signing_key` in the config."""
    value = os.environ.get("HWD_SIGNING_KEY") or load_config().get("signing_key")
    return Path(value).expanduser() if value else None


# ---- keys ---------------------------------------------------------------------------
def ssh_keygen() -> str | None:
    return shutil.which("ssh-keygen")


def _env() -> dict:
    """The environment for ssh-keygen: without ssh-agent, so the key is unlocked here and now."""
    env = dict(os.environ)
    env.pop("SSH_AUTH_SOCK", None)
    return env


def _run(args: list[str], **kw) -> subprocess.CompletedProcess:
    exe = ssh_keygen()
    if not exe:
        raise SignError("ssh-keygen not found")
    return subprocess.run([exe, *args], env=_env(), check=False, **kw)


def split_key(line: str) -> tuple[str, str]:
    """('ssh-ed25519', 'AAAA…') from a public key line ('type base64 [comment]')."""
    parts = (line or "").split()
    if len(parts) < 2:
        raise SignError(f"not a public key: {line!r}")
    try:
        base64.b64decode(parts[1], validate=True)
    except (binascii.Error, ValueError) as exc:
        raise SignError(f"not a public key: {line!r}") from exc
    return parts[0], parts[1]


def fingerprint(line: str) -> str:
    """SHA256 fingerprint, as `ssh-keygen -l` shows it."""
    _, blob = split_key(line)
    digest = hashlib.sha256(base64.b64decode(blob)).digest()
    return "SHA256:" + base64.b64encode(digest).decode().rstrip("=")


def public_key(private: Path) -> str:
    pub = private.with_name(private.name + ".pub")
    if not pub.exists():
        raise SignError(f"public key not found: {pub}")
    line = pub.read_text(encoding="utf-8").strip()
    kind, blob = split_key(line)
    return f"{kind} {blob}"


def has_passphrase(private: Path) -> bool:
    """True if the private key cannot be read without a passphrase."""
    if not private.exists():
        raise SignError(f"private key not found: {private}")
    proc = _run(["-y", "-P", "", "-f", str(private)], stdin=subprocess.DEVNULL, capture_output=True, text=True)
    if proc.returncode == 0:
        return False
    if "passphrase" in (proc.stderr or "").lower():
        return True
    raise SignError((proc.stderr or "").strip() or f"cannot read {private}")


def new_key(path: Path, comment: str) -> None:
    """Create a key with ssh-keygen, which asks for the passphrase on the terminal."""
    path.parent.mkdir(parents=True, exist_ok=True)
    proc = _run(["-t", "ed25519", "-f", str(path), "-C", comment])
    if proc.returncode != 0:
        raise SignError("ssh-keygen could not create the key")


# ---- statements ---------------------------------------------------------------------
def canonical(statement: dict) -> bytes:
    return json.dumps(statement, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def file_sha256(path: Path) -> str | None:
    return hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None


def sign(statement: dict, private: Path) -> str:
    """Sign a statement; ssh-keygen asks for the passphrase on the terminal. Returns the armored signature."""
    if not has_passphrase(private):
        raise SignError("no_passphrase")
    with tempfile.TemporaryDirectory(prefix="hwd-sign-") as tmp:
        msg = Path(tmp) / "statement.json"
        msg.write_bytes(canonical(statement))
        proc = _run(["-Y", "sign", "-f", str(private), "-n", NAMESPACE, str(msg)], capture_output=True, text=True)
        sig = msg.with_name(msg.name + ".sig")
        if proc.returncode != 0 or not sig.exists():
            err = (proc.stderr or "").strip()
            if "incorrect passphrase" in err:
                raise SignError("incorrect passphrase")
            raise SignError(err.splitlines()[-1] if err else "signing failed")
        return sig.read_text(encoding="utf-8")


def _compact(date: str | None) -> str | None:
    return date.replace("-", "") if date else None


def verify(statement: dict, signature: str, principal: str, key_line: str,
           since: str | None = None, until: str | None = None, on: str | None = None) -> bool:
    """True if `signature` is `principal`'s signature of `statement` with `key_line`, valid on date `on`."""
    kind, blob = split_key(key_line)
    opts = [f'namespaces="{NAMESPACE}"']
    if since:
        opts.append(f'valid-after="{_compact(since)}"')
    if until:
        opts.append(f'valid-before="{_compact(until)}"')
    with tempfile.TemporaryDirectory(prefix="hwd-verify-") as tmp:
        allowed = Path(tmp) / "allowed_signers"
        allowed.write_text(f"{principal} {','.join(opts)} {kind} {blob}\n", encoding="utf-8")
        sig = Path(tmp) / "statement.sig"
        sig.write_text(signature, encoding="utf-8")
        args = ["-Y", "verify", "-f", str(allowed), "-I", principal, "-n", NAMESPACE, "-s", str(sig)]
        if on:
            args += ["-O", f"verify-time={_compact(on)}"]
        proc = _run(args, input=canonical(statement), capture_output=True)
    return proc.returncode == 0


# ---- people -------------------------------------------------------------------------
def people_content(data: dict) -> dict:
    """What an owner signs in people.yaml: everything but the signature."""
    return copy.deepcopy({k: v for k, v in data.items() if k != "signature"})


def people_statement(project: str, data: dict) -> dict:
    """What an owner signs: the digest of the people list as it is, everything but the signature."""
    return {"kind": PEOPLE_KIND, "project": project,
            "sha256": hashlib.sha256(canonical(people_content(data))).hexdigest()}


def persons(data: Any) -> list[dict]:
    items = data.get("people") if isinstance(data, dict) else None
    return [p for p in items or [] if isinstance(p, dict)]


def person(data: Any, pid: str) -> dict | None:
    return next((p for p in persons(data) if p.get("id") == pid), None)


def key_entries(p: dict) -> list[dict]:
    return [k for k in p.get("keys") or [] if isinstance(k, dict) and k.get("key")]


def find_key(data: Any, fp: str) -> tuple[dict, dict] | tuple[None, None]:
    """(person, key entry) that holds the key with fingerprint `fp`."""
    for p in persons(data):
        for k in key_entries(p):
            try:
                if fingerprint(k["key"]) == fp:
                    return p, k
            except SignError:
                continue
    return None, None


def owners(data: Any) -> list[str]:
    return [o for o in (data.get("owners") if isinstance(data, dict) else None) or [] if isinstance(o, str)]


def self_review_allowed(data: Any) -> bool:
    policy = data.get("policy") if isinstance(data, dict) else None
    return bool((policy or {}).get("self_review", True))


def pinned_keys() -> set[str]:
    """Owner keys this machine trusts, like known_hosts: `trusted_keys` in the config (`hwd key trust`) and
    HWD_TRUSTED_KEYS (fingerprints separated by spaces or commas; the way to pin them in CI)."""
    env = os.environ.get("HWD_TRUSTED_KEYS", "").replace(",", " ").split()
    cfg = load_config().get("trusted_keys") or []
    return {f.strip() for f in [*env, *cfg] if isinstance(f, str) and f.strip()}


def own_fingerprint() -> str | None:
    key = signing_key()
    if not key:
        return None
    try:
        return fingerprint(public_key(key))
    except SignError:
        return None


def entry(role: str, by: str, date: str, fp: str, statement: dict, signature: str) -> dict:
    return {"role": role, "by": by, "date": date, "key": fp, "signed": statement, "sig": signature}


def check_entry(data: Any, e: Any) -> str | None:
    """None if the signature entry is valid against the people list; otherwise why not."""
    if not isinstance(e, dict) or not isinstance(e.get("signed"), dict) or not e.get("sig"):
        return "malformed"
    st = e["signed"]
    if st.get("by") != e.get("by") or st.get("date") != e.get("date"):
        return "mismatch"
    p, k = find_key(data, e.get("key") or "")
    if not p or p.get("id") != e.get("by"):
        return "unknown_key"
    ok = verify(st, e["sig"], p["id"], k["key"], since=k.get("since"), until=k.get("until"), on=e.get("date"))
    return None if ok else "bad_signature"
