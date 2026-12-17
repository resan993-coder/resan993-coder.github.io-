#!/usr/bin/env python3
"""One-time Pharmacy Price Hub signing setup. Run on the repository owner's device.

Never runs in Actions; does not print the private key, password, or GitHub token.
Requires Python 3.9+, GitHub CLI (gh), and a JDK (keytool).
"""
import base64
import json
import os
import secrets
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path

REPO = "resan993-coder/resan993-coder.github.io-"
OWNER = "resan993-coder"
RELEASE = "pharmacy-hub-release"
CHANNEL = "pharmacy-hub-update-channel"
SECRET_NAMES = {"PHUB_KEYSTORE_B64", "PHUB_KEYSTORE_PASSWORD"}
BACKUP = Path.home() / ".pharmacyhub-signing-backup"
KEY = BACKUP / "pharmacyhub.p12"
PASSWORD = BACKUP / "password.txt"
MARKER = BACKUP / "setup.json"


def run(*args, input_data=None, capture=True, env=None):
    result = subprocess.run(
        list(args), input=input_data, capture_output=capture, env=env,
        check=False,
    )
    if result.returncode:
        # Never echo raw subprocess output that might contain credentials.
        raise RuntimeError(f"{Path(args[0]).name} failed (exit {result.returncode}).")
    return result.stdout if capture else b""


def gh(*args, input_data=None, capture=True):
    return run("gh", *args, input_data=input_data, capture=capture)


def api(path):
    return json.loads(gh("api", "--hostname", "github.com", path))


def secret_names():
    rows = json.loads(gh("secret", "list", "-R", REPO, "--json", "name"))
    return {x["name"] for x in rows} & SECRET_NAMES


def channel_version():
    obj = api(f"repos/{REPO}/contents/update.json?ref={CHANNEL}")
    return json.loads(base64.b64decode(obj["content"]))["versionCode"]


def ensure_login():
    status = subprocess.run(["gh", "auth", "status", "--hostname", "github.com"],
                            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    if status.returncode:
        print("GitHub needs one-time authorization. Follow its official sign-in prompt.")
        gh("auth", "login", "--hostname", "github.com", "--web",
           "--git-protocol", "https", capture=False)
    login = api("user")["login"]
    if login.lower() != OWNER.lower():
        raise RuntimeError(f"Signed in as {login}, not {OWNER}. Switch to the repository owner's account.")
    perms = api(f"repos/{REPO}").get("permissions", {})
    if not perms.get("admin"):
        raise RuntimeError("The signed-in account does not have admin access to this repository.")


def make_backup():
    if BACKUP.exists():
        raise RuntimeError(f"A signing backup already exists: {BACKUP}. No files were overwritten.")
    BACKUP.mkdir(mode=0o700)
    if os.name == "nt":
        import csv
        # Limit the new folder to the current Windows identity; the enclosed
        # key and password inherit its ACL.
        identity = run("whoami", "/user", "/fo", "csv", "/nh").decode(errors="replace")
        sid = next(csv.reader(identity.strip().splitlines()))[1]
        run("icacls", str(BACKUP), "/inheritance:r", "/grant:r", f"*{sid}:(OI)(CI)F")
    password = secrets.token_urlsafe(32)
    fd = os.open(PASSWORD, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(fd, "w", encoding="ascii") as f:
        f.write(password)
    env = os.environ.copy()
    env["PHUB_LOCAL_KEY_PASSWORD"] = password
    run("keytool", "-genkeypair", "-storetype", "PKCS12", "-keystore", str(KEY),
        "-storepass:env", "PHUB_LOCAL_KEY_PASSWORD", "-keypass:env", "PHUB_LOCAL_KEY_PASSWORD",
        "-alias", "pharmacyhub", "-keyalg", "RSA", "-keysize", "3072",
        "-validity", "10000", "-dname", "CN=Pharmacy Price Hub,O=Pharmacy Price Hub,C=LY",
        "-noprompt", env=env)
    if os.name != "nt":
        KEY.chmod(0o600)
    write_marker([])
    print(f"Encrypted signing key and local recovery password saved in: {BACKUP}")
    print("Keep this folder private, and make an encrypted backup controlled by you.")


def write_marker(uploaded):
    temp = MARKER.with_suffix(".tmp")
    fd = os.open(temp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump({"repository": REPO, "uploaded_by_this_setup": sorted(uploaded)}, f)
    os.replace(temp, MARKER)


def validate_backup():
    if not (KEY.is_file() and PASSWORD.is_file() and MARKER.is_file()):
        raise RuntimeError("Incomplete local backup. Keep it private and get assistance; do not regenerate.")
    obj = json.loads(MARKER.read_text(encoding="utf-8"))
    if obj.get("repository") != REPO:
        raise RuntimeError("This backup belongs to a different repository.")
    uploaded = set(obj.get("uploaded_by_this_setup", []))
    if uploaded - SECRET_NAMES:
        raise RuntimeError("Unrecognized backup record.")
    pw = PASSWORD.read_text(encoding="ascii")
    if len(pw) < 20:
        raise RuntimeError("Invalid local password.")
    env = os.environ.copy()
    env["PHUB_LOCAL_KEY_PASSWORD"] = pw
    run("keytool", "-list", "-storetype", "PKCS12", "-keystore", str(KEY),
        "-storepass:env", "PHUB_LOCAL_KEY_PASSWORD", "-alias", "pharmacyhub", env=env)
    return uploaded, pw


def trigger_validation():
    # The repository owner can trigger the existing protected test build with a
    # tiny READY commit. No source change, key material or password is committed.
    path = f"repos/{REPO}/contents/v3/READY"
    obj = api(path + f"?ref={RELEASE}")
    msg = "Permanent signing configuration validation requested " + datetime.now(timezone.utc).isoformat()
    payload = json.dumps({
        "message": "Validate permanent Pharmacy Hub signing",
        "content": base64.b64encode((msg+"\n").encode()).decode(),
        "branch": RELEASE,
        "sha": obj["sha"],
    }).encode()
    gh("api", "--hostname", "github.com", "--method", "PUT", path,
       "--input", "-", input_data=payload)
    print("A new signing-validation build was requested.")
    print("Build status: https://github.com/" + REPO + "/actions")


def main():
    if len(sys.argv) != 1:
        print(__doc__)
        return 0 if sys.argv[1:] in (["--help"], ["-h"]) else 2
    for command in ("gh", "keytool"):
        if not shutil.which(command):
            raise RuntimeError(f"Required program not found: {command}. Install GitHub CLI and a Java JDK first.")
    os.umask(0o077)
    ensure_login()
    current = secret_names()
    print(f"GitHub connection verified for {REPO}. Signing secret names present: {len(current)}/2.")
    if channel_version() > 0:
        raise RuntimeError("A production update already exists. No signing key will be generated or replaced.")
    if current == SECRET_NAMES:
        print("Both signing secrets already exist. They will not be changed.")
        trigger_validation()
        return 0
    if BACKUP.exists():
        uploaded, pw = validate_backup()
        if current != uploaded:
            raise RuntimeError("Existing GitHub secret names do not match the recorded previous setup. No secret will be overwritten.")
    else:
        if current:
            raise RuntimeError("A signing secret already exists without a verified local backup. No replacement is attempted.")
        make_backup()
        uploaded, pw = validate_backup()

    # Only upload missing names. Pass data through stdin, not command arguments.
    for name, data in (
        ("PHUB_KEYSTORE_B64", base64.b64encode(KEY.read_bytes())),
        ("PHUB_KEYSTORE_PASSWORD", pw.encode("ascii")),
    ):
        if name in uploaded:
            continue
        if secret_names() != uploaded:
            raise RuntimeError("The repository's secret names changed concurrently. No further changes made.")
        gh("secret", "set", name, "-R", REPO, input_data=data)
        uploaded.add(name)
        write_marker(uploaded)
        print(f"{name}: stored in GitHub Actions (value hidden).")

    if secret_names() != SECRET_NAMES:
        raise RuntimeError("GitHub did not confirm both expected secret names.")
    print("Permanent signing secrets configured. Starting validation.")
    trigger_validation()
    print("Setup finished. Keep the local recovery folder safe; never send it in chat.")
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (RuntimeError, OSError, ValueError, KeyError) as e:
        print("Setup stopped:", e, file=sys.stderr)
        sys.exit(1)
