# llama.cpp runtime source

The tested llama.cpp upstream source is tracked as a Git submodule at `third_party/llama.cpp`, pinned to the commit in `llama.cpp.commit` (llama.cpp v1.2.0, commit `7b923e60af99239b876f33c192b736623ab573cf`).

Clone this project with `--recurse-submodules`. If the runtime source is absent, `scripts/build-llama.sh` explicitly initializes the pinned submodule, verifies its commit, configures the CPU/Apple Accelerate build used for this Intel Mac, and builds the `llama` executable. The tested host lacks the Metal compiler, so this reproducible default disables Metal. The build defaults to no embedded web UI and makes no build-time asset download; pass `--with-chat-ui` to explicitly allow CMake to fetch its prebuilt web UI assets from Hugging Face. Review the upstream source/license before changing the pin.

`LLAMA_CPP_SOURCE=/path/to/llama.cpp` may override the build checkout; the override must be at the pinned commit. Runtime source is separate from this manager's own code.
