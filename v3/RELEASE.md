# Pharmacy Price Hub release process

Permanent Android application ID: `ly.pharmacyhub.release`.
Never change this ID for a normal update. Never regenerate or publish the production signing key. GitHub Actions secrets `PHUB_KEYSTORE_B64` and `PHUB_KEYSTORE_PASSWORD` hold the protected PKCS12 keystore (alias pharmacyhub) and password. Store a secure owner-controlled backup separately. The public repository must never contain them.

The permanent source branch is `pharmacy-hub-release`. Modify and test features here. Bump both versionCode (strictly increasing integer) and versionName (numeric dotted version) in v3/release.json; set publish to true only for an approved production release, update release notes, and update v3/READY to trigger the workflow. The direct SDK build reads versions from release.json; keep the Gradle fallback aligned.

A test build without signing secrets must never be distributed. Production builds are published only after checks and emulator tests succeed. Publication creates immutable versioned APK and ZIP assets, then advances update.json on the dedicated pharmacy-hub-update-channel branch. The previous certificate fingerprint and strictly increasing version are enforced.

The updater checks the channel on launch (at most every six hours after successful checks), or immediately via More → Check for app updates. It downloads over HTTPS, checks size, SHA-256, package identifier, version and installed signing certificate, and requests Android installer confirmation. It does not silently install. Normal upgrades preserve the Android app's data and WebView IndexedDB origin https://hub.local/index.html. Schema migrations must preserve or explicitly migrate existing private records and favorites. Keep backups before major releases.

v5.1 and earlier have distinct application IDs and temporary signing keys. Users need a one-time installation of the first production release, with private data backup/export and restore where needed. No test APK should be offered as that initial production installation.

The editing password remains a simple client-side accidental-change guard, not server authorization. This release does not change catalog permissions.
