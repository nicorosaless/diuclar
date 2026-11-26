#!/bin/sh
set -eu
cd "$(dirname "$0")"
name=ainahack-salamandra:2606-q5
cache_dir="${XDG_CACHE_HOME:-$HOME/.cache}/ainahack26"
file="$cache_dir/salamandra.gguf"
url=https://huggingface.co/mradermacher/salamandra-7b-instruct-2606-GGUF/resolve/8bcd7d8d8545749ef73b3046f7cb5cd64d8c70c1/salamandra-7b-instruct-2606.Q5_K_M.gguf
mkdir -p "$cache_dir"
ollama list >/dev/null
if [ ! -f "$file" ] || [ "$(wc -c < "$file" | tr -d ' ')" != 5591909088 ]; then
    curl --fail --location --retry 3 --continue-at - --output "$file" "$url"
fi
echo "b36a6fee5d023d4c7279ce8006c089e422464d1270624f30ee70fd57bdabf195  $file" | shasum -a 256 -c -
cp Modelfile "$cache_dir/Modelfile"
ollama create "$name" -f "$cache_dir/Modelfile"
