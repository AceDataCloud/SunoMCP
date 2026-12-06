#!/usr/bin/env bash
# Publish from a draft and verify both attachments before making it public.
set -euo pipefail
cd "$1"
archive=( *.zip )
tag="openai-${archive[0]%.zip}"
assets=( "${archive[0]}" "${archive[0]}.sha256" )
common=( --repo "$GITHUB_REPOSITORY" )
if ! gh release view "$tag" "${common[@]}" --json isDraft,assets > release.json; then
  gh release create "$tag" "${common[@]}" --target "$GITHUB_SHA" --draft --latest=false \
    --title "${archive[0]%.zip}" --notes "Portable plugin ZIP for OpenAI Platform review."
  gh release view "$tag" "${common[@]}" --json isDraft,assets > release.json
fi

mkdir -p verify
for asset in "${assets[@]}"; do
  if ! jq -e --arg name "$asset" '.assets | any(.name == $name)' release.json >/dev/null; then
    # Repair only an interrupted draft. Published versions are immutable.
    if ! jq -e '.isDraft' release.json >/dev/null; then
      echo "Published $tag is missing $asset. Increment the package version." >&2
      exit 1
    fi
    gh release upload "$tag" "$asset" "${common[@]}"
  fi
  gh release download "$tag" "${common[@]}" --pattern "$asset" --dir verify --clobber
  if ! cmp "$asset" "verify/$asset"; then
    echo "Different contents already exist for $tag. Increment the package version." >&2
    exit 1
  fi
done
if jq -e '.isDraft' release.json >/dev/null; then
  gh release edit "$tag" "${common[@]}" --draft=false --latest=false
fi
