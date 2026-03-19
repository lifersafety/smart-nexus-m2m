#!/bin/bash
# Usage: ./dump_folder.sh [source_dir] [output_file]

SRC="${1:-.}"
OUT="${2:-full_dump.txt}"

find "$SRC" -type f -print0 | while IFS= read -r -d '' file; do
    echo "========== $file =========="
    cat "$file"
    echo -e "\n"
done > "$OUT"

echo "Dumped $(find "$SRC" -type f | wc -l) files to $OUT"
