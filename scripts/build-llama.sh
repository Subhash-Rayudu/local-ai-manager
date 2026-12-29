#!/bin/sh
set -eu

ROOT="$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)"
PINNED_COMMIT="$(tr -d '[:space:]' < "$ROOT/runtime/llama.cpp.commit")"
SOURCE="${LLAMA_CPP_SOURCE:-$ROOT/third_party/llama.cpp}"
BUILD_DIR="$SOURCE/build"
JOBS="${BUILD_JOBS:-$(sysctl -n hw.ncpu 2>/dev/null || printf '4')}"
WITH_CHAT_UI=0

if [ "$#" -gt 1 ] || { [ "$#" -eq 1 ] && [ "$1" != "--with-chat-ui" ]; }; then
	printf 'Usage: %s [--with-chat-ui]\n' "$0" >&2
	exit 2
fi
if [ "$#" -eq 1 ]; then
	WITH_CHAT_UI=1
	printf 'Building with the embedded chat UI. CMake may download prebuilt UI assets from Hugging Face; no prompts are sent.\n'
else
	printf 'Building without embedded web UI to avoid build-time network access. Use --with-chat-ui to opt in.\n'
fi

if ! command -v cmake >/dev/null 2>&1; then
	USER_BASE="$(python3 -c 'import site; print(site.USER_BASE)')"
	PATH="$USER_BASE/bin:$PATH"
	export PATH
fi

if ! command -v git >/dev/null 2>&1 || ! command -v cmake >/dev/null 2>&1; then
	printf 'git and cmake are required. Install them before building llama.cpp.\n' >&2
	exit 1
fi

if ! git -C "$SOURCE" rev-parse --git-dir >/dev/null 2>&1; then
	if [ "$SOURCE" = "$ROOT/third_party/llama.cpp" ]; then
		git -C "$ROOT" submodule update --init --depth 1 third_party/llama.cpp
	else
		mkdir -p "$(dirname -- "$SOURCE")"
		git clone --filter=blob:none --no-checkout https://github.com/ggml-org/llama.cpp "$SOURCE"
		git -C "$SOURCE" fetch --depth 1 origin "$PINNED_COMMIT"
		git -C "$SOURCE" checkout --detach "$PINNED_COMMIT"
	fi
fi

ACTUAL_COMMIT="$(git -C "$SOURCE" rev-parse HEAD)"
if [ "$ACTUAL_COMMIT" != "$PINNED_COMMIT" ]; then
	printf 'llama.cpp source revision mismatch.\nExpected: %s\nFound:    %s\n' "$PINNED_COMMIT" "$ACTUAL_COMMIT" >&2
	printf 'Review the upstream change, then update runtime/llama.cpp.commit intentionally.\n' >&2
	exit 1
fi

"$(command -v cmake)" -S "$SOURCE" -B "$BUILD_DIR" \
	-DCMAKE_BUILD_TYPE=Release \
	-DGGML_NATIVE=ON \
	-DGGML_ACCELERATE=ON \
	-DGGML_METAL=OFF \
	-DLLAMA_BUILD_SERVER=ON \
	-DLLAMA_BUILD_APP=ON \
	-DLLAMA_BUILD_TESTS=OFF \
	-DLLAMA_BUILD_EXAMPLES=OFF \
	-DLLAMA_USE_PREBUILT_UI="$([ "$WITH_CHAT_UI" -eq 1 ] && printf ON || printf OFF)"
"$(command -v cmake)" --build "$BUILD_DIR" --target llama-app --parallel "$JOBS"

if [ ! -x "$BUILD_DIR/bin/llama" ]; then
	printf 'Build completed without the expected executable: %s\n' "$BUILD_DIR/bin/llama" >&2
	exit 1
fi
printf 'Built llama.cpp %s: %s\n' "$PINNED_COMMIT" "$BUILD_DIR/bin/llama"
