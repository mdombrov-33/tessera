#!/bin/sh
# The release workflow substitutes a fixed version before publishing this file.
/bin/sh <<'TESSERA_INSTALL'
set -eu
umask 077
version='@VERSION@'
if ! printf '%s\n' "$version" | grep -Eq '^v[0-9]+\.[0-9]+\.[0-9]+-alpha\.[0-9]+$'; then
  echo "Use the installer from a Tessera release." >&2
  exit 1
fi
suffix=
case "$(uname -s):$(uname -m)" in
  Darwin:arm64) platform=darwin_arm64 ;;
  Darwin:x86_64) platform=darwin_amd64 ;;
  Linux:x86_64) platform=linux_amd64 ;;
  Linux:aarch64|Linux:arm64) platform=linux_arm64 ;;
  MINGW*:x86_64|MSYS*:x86_64) platform=windows_amd64; suffix=.exe ;;
  *) echo "Unsupported Tessera platform." >&2; exit 1 ;;
esac
case "${SHELL##*/}" in
  zsh) profile="${ZDOTDIR:-$HOME}/.zshrc" ;;
  bash)
    profile="$HOME/.bash_profile"
    if [ ! -e "$profile" ]; then
      if [ -f "$HOME/.bash_login" ]; then
        profile="$HOME/.bash_login"
      elif [ -f "$HOME/.profile" ]; then
        profile="$HOME/.profile"
      fi
    fi ;;
  *) echo "Use Bash or Zsh to install Tessera." >&2; exit 1 ;;
esac
base="https://github.com/mdombrov-33/tessera/releases/download/$version"
asset="tessera_${version#v}_${platform}_standalone${suffix}"
line='export PATH="$HOME/.local/share/tessera/bin:$PATH"'
bin="$HOME/.local/share/tessera/bin"
if [ "$platform" = windows_amd64 ]; then
  bin="$(cygpath -u "$LOCALAPPDATA")/Tessera/bin"
  line='export PATH="$(cygpath -u "$LOCALAPPDATA")/Tessera/bin:$PATH"'
fi
target="$bin/tessera$suffix"
mkdir -p "$bin"
tmp=$(mktemp -d "$bin/.tessera.XXXXXXXX")
trap 'rm -rf "$tmp"' EXIT
download() {
  curl --proto '=https' --proto-redir '=https' --fail --silent --show-error --location \
    --retry 3 --output "$tmp/$1" "$base/$1"
}
printf 'Downloading Tessera %s for %s\n' "$version" "$platform"
checksums="tessera_${version#v}_checksums.txt"
download "$checksums"
partial="$bin/.$asset.part"
if [ -L "$partial" ] || { [ -e "$partial" ] && [ ! -f "$partial" ]; }; then
  echo "Check the partial download before retrying." >&2
  exit 1
fi
if [ -f "$partial" ]; then
  mv "$partial" "$tmp/$asset"
fi
if ! curl --proto '=https' --proto-redir '=https' --fail --show-error --location \
  --progress-bar --continue-at - --output "$tmp/$asset" "$base/$asset"; then
  if [ -f "$tmp/$asset" ]; then
    mv "$tmp/$asset" "$partial"
  fi
  echo "Run the install command again to resume." >&2
  exit 1
fi
expected=$(awk -v name="$asset" '$2 == name {print $1}' "$tmp/$checksums")
if command -v shasum >/dev/null 2>&1; then
  actual=$(shasum -a 256 "$tmp/$asset")
else
  actual=$(sha256sum "$tmp/$asset")
fi
if [ "${actual%% *}" != "$expected" ]; then
  echo "Tessera checksum mismatch. Retry the download." >&2
  exit 1
fi
chmod 755 "$tmp/$asset"
if [ "$("$tmp/$asset" --version)" != "tessera version ${version#v}" ]; then
  echo "The executable does not match this release." >&2
  exit 1
fi
if [ -L "$target" ] || { [ -e "$target" ] && [ ! -f "$target" ]; }; then
  echo "Cannot replace $target. Check the existing path." >&2
  exit 1
fi
if [ -f "$target" ] && ! cmp -s "$target" "$tmp/$asset"; then
  echo "A different Tessera executable is installed. Keep it until a migration is available." >&2
  exit 1
fi
enable_path() {
  if [ -L "$1" ] || { [ -e "$1" ] && [ ! -f "$1" ]; }; then
    echo "Check $1 before installing." >&2
    exit 1
  fi
  if ! grep -Fqx "$line" "$1" 2>/dev/null; then
    printf '\n%s\n' "$line" >> "$1"
  fi
}
enable_path "$profile"
if [ "${SHELL##*/}" = bash ]; then
  enable_path "$HOME/.bashrc"
fi
mv -f "$tmp/$asset" "$target"
printf 'Installed Tessera %s.\n' "$version"
TESSERA_INSTALL
case $? in
  0) ;;
  *) return 1 2>/dev/null || exit 1 ;;
esac

# When sourced, activate the verified binary in this terminal too.
case "$(uname -s)" in
  MINGW*|MSYS*) tessera_bin="$(cygpath -u "$LOCALAPPDATA")/Tessera/bin" ;;
  *) tessera_bin="$HOME/.local/share/tessera/bin" ;;
esac
export PATH="$tessera_bin:$PATH"
hash -r
resolved=$(command -v tessera)
if [ "$resolved" != "$tessera_bin/tessera" ] && [ "$resolved" != "$tessera_bin/tessera.exe" ]; then
  echo "Another command named tessera takes precedence. Check type -a tessera." >&2
  return 1 2>/dev/null || exit 1
fi
printf 'Run tessera init in your app directory.\n'
