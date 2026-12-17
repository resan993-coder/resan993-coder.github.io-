# One-time signing authorization

The app is tested, but the signing secret connection is unavailable. Run setup-signing.py locally as the repository owner, with Python 3.9+, GitHub CLI and a Java JDK installed. It uses the official GitHub CLI login, checks that the account is resan993-coder and has administrator access to this exact repository, generates a 3072-bit RSA PKCS12 key only if no production signing configuration exists, stores encrypted Actions secrets via stdin, keeps an owner-controlled backup under the home directory, and triggers a validation-only build by updating v3/READY. No secrets are printed or committed.

The password and encrypted key are recovery material. Keep the folder private and make a separately controlled encrypted backup. Do not share either via chat. If the helper detects an existing production update or inconsistent secrets, it stops rather than overwriting signing identity. After a successful run, check the validation build for Signing mode: production. Publication still requires the release policy in RELEASE.md, including tested build, stable app ID, and certificate continuity.

Run:
    python setup-signing.py

On Windows use the py launcher if needed. On macOS or Linux use python3. GitHub CLI, Python and a JDK must be installed; on a phone this requires a suitable local terminal environment. Never run the script within a public cloud runner or a shared computer because the recovery key must remain under the owner's control.
