#!/usr/bin/env bash
# Test the app's server switch on the Mac, without Xcode: the files that only calculate (which server, where a link
# and a page go) and the watch of the screen's loads (with a web view that is in no window). Usage: bash shell/ios/tools/servers-test/run.sh
set -euo pipefail
here="$(cd "$(dirname "$0")" && pwd)"
app="$here/../../App/App"
out="$(mktemp -d)"
trap 'rm -rf "$out"' EXIT
started=$SECONDS
swiftc -o "$out/servers-test" "$app/ServerList.swift" "$app/ServerMoves.swift" "$app/LinkTarget.swift" \
  "$app/PageRoute.swift" "$app/NavigationWatch.swift" "$here/watch.swift" "$here/main.swift"
"$out/servers-test"
echo "elapsed: $((SECONDS - started))s"
