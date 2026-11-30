#!/bin/bash

# Move all screenshot files in Desktop into their own directory

# Define the Desktop path and the new screenshots directory
desktop_path="$HOME/Desktop"
screenshots_dir="$desktop_path/Screenshots"

# Create the screenshots directory if it doesn't exist
mkdir -p "$screenshots_dir"

# Find all files on the Desktop containing "Screenshot" (case-insensitive)
# and move them to the screenshots directory.
# The 'nullglob' option ensures that if no files match, the loop doesn't fail.
# The 'nocaseglob' option makes the glob pattern case-insensitive.
shopt -s nullglob nocaseglob
for file in "$desktop_path"/*screenshot*; do
  if [[ -f "$file" ]]; then # Ensure it's a regular file
    echo "Moving '$file' to '$screenshots_dir/'"
    mv "$file" "$screenshots_dir/"
  fi
done
shopt -u nullglob nocaseglob # Unset the options after use

echo "Screenshot organization complete."
