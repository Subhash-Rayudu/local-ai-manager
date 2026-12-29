#!/bin/sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
MODELS_DIR="${LOCAL_AI_MODELS_DIR:-$HOME/Library/Application Support/LocalAI/models}"
MANIFEST="$ROOT/models/manifest.json"

download_one() {
	profile="$1"
	filename="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["filename"])' "$MANIFEST" "$profile")"
	url="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["url"])' "$MANIFEST" "$profile")"
	expected_size="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["size_bytes"])' "$MANIFEST" "$profile")"
	expected_hash="$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["sha256"])' "$MANIFEST" "$profile")"
	destination="$MODELS_DIR/$filename"
	directory="$(dirname -- "$destination")"
	mkdir -m 700 -p "$directory"

	if [ -f "$destination" ]; then
		actual_size="$(stat -f '%z' "$destination")"
		actual_hash="$(shasum -a 256 "$destination" | awk '{print $1}')"
		if [ "$actual_size" = "$expected_size" ] && [ "$actual_hash" = "$expected_hash" ]; then
			printf '%s already verified; leaving it unchanged.\n' "$destination"
			return
		fi
		printf 'Existing file failed verification and was not changed: %s\n' "$destination" >&2
		exit 1
	fi

	temporary="$(mktemp "$directory/.${profile}.download.XXXXXX")"
	trap 'rm -f "$temporary"' EXIT HUP INT TERM
	printf 'Downloading %s from Hugging Face; inference remains local/offline.\n' "$profile"
	attempt=0
	while ! curl --http1.1 --location --fail --silent --show-error --continue-at - \
		--output "$temporary" "$url"; do
		attempt=$((attempt + 1))
		if [ "$attempt" -ge 5 ]; then
			printf 'Download failed for %s after %s attempts.\n' "$profile" "$attempt" >&2
			exit 1
		fi
		printf 'Download interrupted; resuming %s (attempt %s of 5).\n' "$profile" "$((attempt + 1))" >&2
		sleep 2
	done
	actual_size="$(stat -f '%z' "$temporary")"
	actual_hash="$(shasum -a 256 "$temporary" | awk '{print $1}')"
	if [ "$actual_size" != "$expected_size" ] || [ "$actual_hash" != "$expected_hash" ]; then
		printf 'Downloaded file verification failed for %s.\nExpected size/hash: %s %s\nActual size/hash:   %s %s\n' \
			"$profile" "$expected_size" "$expected_hash" "$actual_size" "$actual_hash" >&2
		exit 1
	fi
	chmod 600 "$temporary"
	mv "$temporary" "$destination"
	trap - EXIT HUP INT TERM
	printf 'Verified and installed %s\n' "$destination"
}

if [ "$#" -eq 0 ]; then
	download_one qwen-general
	download_one qwen-code
	download_one qwen-strong
	download_one qwen-fast
	download_one nemotron-agent
else
	for profile in "$@"; do
		case "$profile" in
			qwen-general|qwen-code|qwen-strong|qwen-fast|nemotron-agent) download_one "$profile" ;;
			*) printf 'Unknown profile: %s (choose qwen-general, qwen-code, qwen-strong, qwen-fast, or nemotron-agent)\n' "$profile" >&2; exit 2 ;;
		esac
	done
fi
