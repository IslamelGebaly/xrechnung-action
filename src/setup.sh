#!/usr/bin/env bash
# Downloads the official KoSIT validator and the XRechnung validator configuration,
# verifies their SHA-256 checksums, and unpacks them into a per-version cache folder.
# Also reports whether a Java 11+ runtime is already on the PATH.
set -euo pipefail

VALIDATOR_VERSION="1.6.3"
VALIDATOR_URL="https://repo1.maven.org/maven2/org/kosit/validator/${VALIDATOR_VERSION}/validator-${VALIDATOR_VERSION}-standalone.jar"
VALIDATOR_SHA256="799e64befca97d4080e03608c80b85dd5a5ecc5f4ae4f35d1116ec2855b9a7c9"

CONFIG_RELEASE="v2026-08-31"
CONFIG_NAME="xrechnung-3.0.2-validator-configuration-2026-08-31"
CONFIG_URL="https://github.com/itplr-kosit/validator-configuration-xrechnung/releases/download/${CONFIG_RELEASE}/${CONFIG_NAME}.zip"
CONFIG_SHA256="2530cd107c414511c5d0462ec10f886910395abfca820db82e83d70bf01221a8"

out() { if [ -n "${GITHUB_OUTPUT:-}" ]; then echo "$1=$2" >> "$GITHUB_OUTPUT"; else echo "$1=$2"; fi; }

sha256_of() {
  if command -v sha256sum >/dev/null 2>&1; then sha256sum "$1" | cut -d' ' -f1
  else shasum -a 256 "$1" | cut -d' ' -f1; fi
}

download() { # url target expected_sha
  local url="$1" target="$2" expected="$3"
  curl -fsSL --retry 3 --retry-delay 2 -o "$target.part" "$url"
  local actual; actual="$(sha256_of "$target.part")"
  if [ "$actual" != "$expected" ]; then
    echo "::error title=rechnungpasst::Checksum mismatch for $url (expected $expected, got $actual)"
    rm -f "$target.part"; exit 1
  fi
  mv "$target.part" "$target"
}

# --- Java ---------------------------------------------------------------
java_major=0
if command -v java >/dev/null 2>&1; then
  ver_line="$(java -version 2>&1 | grep -i 'version' | head -n1 || true)"
  ver="$(printf '%s' "$ver_line" | sed -E 's/.*version "([^"]+)".*/\1/')"
  case "$ver" in
    1.*) java_major="$(printf '%s' "$ver" | cut -d. -f2)" ;;
    *)   java_major="$(printf '%s' "$ver" | cut -d. -f1 | tr -cd '0-9')" ;;
  esac
fi
if [ "${java_major:-0}" -ge 11 ] 2>/dev/null; then out java-found true; else out java-found false; fi

# --- Validator + configuration ------------------------------------------
base="${RUNNER_TOOL_CACHE:-${HOME}/.cache}/rechnungpasst-action/validator-${VALIDATOR_VERSION}_${CONFIG_NAME}"
mkdir -p "$base"
if [ ! -f "$base/validator.jar" ]; then
  echo "Downloading KoSIT validator ${VALIDATOR_VERSION} from Maven Central"
  download "$VALIDATOR_URL" "$base/validator.jar" "$VALIDATOR_SHA256"
fi
if [ ! -f "$base/config/scenarios.xml" ]; then
  echo "Downloading XRechnung configuration ${CONFIG_NAME}"
  download "$CONFIG_URL" "$base/config.zip" "$CONFIG_SHA256"
  rm -rf "$base/config.tmp"; mkdir -p "$base/config.tmp"
  if command -v unzip >/dev/null 2>&1; then unzip -q "$base/config.zip" -d "$base/config.tmp"
  else
    PY=python3; command -v python3 >/dev/null 2>&1 || PY=python
    "$PY" -I -m zipfile -e "$base/config.zip" "$base/config.tmp"
  fi
  rm -rf "$base/config"; mv "$base/config.tmp" "$base/config"; rm -f "$base/config.zip"
fi

out validator-jar "$base/validator.jar"
out config-dir "$base/config"
out validator-version "$VALIDATOR_VERSION"
out config-name "$CONFIG_NAME"
