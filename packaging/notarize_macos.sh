#!/usr/bin/env bash
# 对已构建的 macOS .app 做 Developer ID 签名 + Apple 公证（notarization）+ 装订。
# 仅 macOS 上运行；凭据全部通过环境变量传入（CI 里来自仓库 Secrets），
# 缺任一变量时直接失败，不会产出"看起来已签名"的半成品。
#
# 需要的环境变量：
#   MACOS_CERTIFICATE           base64 编码的 Developer ID Application .p12 证书
#   MACOS_CERTIFICATE_PASSWORD  .p12 密码
#   MACOS_KEYCHAIN_PASSWORD     临时 keychain 密码（CI 内自定，不对外使用）
#   MACOS_SIGN_IDENTITY         证书的 Common Name，如 "Developer ID Application: Name (TEAMID)"
#   APPLE_ID                    Apple ID 邮箱
#   APPLE_TEAM_ID               Apple Developer Team ID
#   APPLE_APP_PASSWORD          app 专用密码（appleid.apple.com 生成）
#
# 用法：bash packaging/notarize_macos.sh release/MaxTiC-Next-Studio.app
set -euo pipefail

APP="${1:?用法: packaging/notarize_macos.sh path/to/MaxTiC-Next-Studio.app}"
for var in MACOS_CERTIFICATE MACOS_CERTIFICATE_PASSWORD MACOS_KEYCHAIN_PASSWORD \
           MACOS_SIGN_IDENTITY APPLE_ID APPLE_TEAM_ID APPLE_APP_PASSWORD; do
    if [ -z "${!var:-}" ]; then
        echo "缺少环境变量：$var" >&2
        exit 2
    fi
done
if [ ! -d "$APP" ]; then
    echo "找不到 .app：$APP" >&2
    exit 2
fi

WORK="$(mktemp -d "${RUNNER_TEMP:-/tmp}/maxtic-notarize.XXXXXX")"
KEYCHAIN="$WORK/signing.keychain-db"
CERT="$WORK/certificate.p12"
ZIP="$WORK/notarize.zip"
cleanup() {
    security delete-keychain "$KEYCHAIN" >/dev/null 2>&1 || true
    rm -rf "$WORK"
}
trap cleanup EXIT

printf '%s' "$MACOS_CERTIFICATE" | /usr/bin/base64 -D > "$CERT"

security create-keychain -p "$MACOS_KEYCHAIN_PASSWORD" "$KEYCHAIN"
security set-keychain-settings -lut 21600 "$KEYCHAIN"
security unlock-keychain -p "$MACOS_KEYCHAIN_PASSWORD" "$KEYCHAIN"
security import "$CERT" -P "$MACOS_CERTIFICATE_PASSWORD" -A -k "$KEYCHAIN"
security set-key-partition-list -S apple-tool:,apple: -s \
    -k "$MACOS_KEYCHAIN_PASSWORD" "$KEYCHAIN" >/dev/null
security list-keychains -d user -s "$KEYCHAIN" $(security list-keychains -d user | tr -d '"')

# hardened runtime 是公证的硬性要求；--deep 覆盖 PyInstaller 包内嵌套的 Qt/动态库
codesign --deep --force --options runtime --timestamp \
    --sign "$MACOS_SIGN_IDENTITY" "$APP"
codesign --verify --deep --strict --verbose=2 "$APP"

ditto -c -k --keepParent "$APP" "$ZIP"
xcrun notarytool submit "$ZIP" \
    --apple-id "$APPLE_ID" \
    --team-id "$APPLE_TEAM_ID" \
    --password "$APPLE_APP_PASSWORD" \
    --wait
xcrun stapler staple "$APP"
xcrun stapler validate "$APP"
echo "已完成签名、公证与装订：$APP"