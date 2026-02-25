"""Built-in alias registry (best-effort).

This is intentionally small. In real deployments, users can install packs by
package name or editable path.

Aliases exist to support commands like:

  blockbus install webtools
"""

ALIAS_TO_PACKAGE: dict[str, str] = {
    # Examples (replace with real packages in your environment)
    "webtools": "blockbus-tools-web",
    "secops": "blockbus-tools-secops",
    "fs": "blockbus-fs",
    "blockbus-fs": "blockbus-fs",
    "http": "blockbus-http",
    "blockbus-http": "blockbus-http",
}