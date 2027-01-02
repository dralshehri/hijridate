#!/bin/bash
set -euo pipefail

#
# Copyright (c) Mohammed Alshehri
#

# Script: zenodo-upload.sh
#
# Description:
# Publishes a release on Zenodo as a new version of the record named by the
# DOI in CITATION.cff, with the metadata taken from that file. It waits before
# every Zenodo request and retries a refused one, because Zenodo refuses
# requests that arrive too close together. A run that stops partway leaves its
# draft on Zenodo, and the next run continues from that draft.
#
# Usage: bash zenodo-upload.sh <tag>
#
# Prerequisites:
# - Run from a directory holding the tag's CITATION.cff and the release files
#   in 'dist'
# - ZENODO_ACCESS_TOKEN is set, with the deposit:write and deposit:actions scopes
# - curl, jq and yq are installed

handle_error() {
  echo -e "\033[31merror:\033[0m $1" >&2
  exit 1
}

# Send one request to Zenodo, and print the response
call() {
  local label="$1" body status=0
  shift
  sleep "$PAUSE"
  echo "$label" >&2
  # A file holds only the last response, where a pipe would also get the refused ones
  body=$(mktemp)
  curl -sS --fail-with-body --retry 3 -o "$body" \
    -H "Authorization: Bearer $ZENODO_ACCESS_TOKEN" "$@" || status=$?
  if [[ $status -ne 0 ]]; then
    cat "$body" >&2
  else
    cat "$body"
  fi
  rm -f "$body"
  return "$status"
}

# List the release files, leaving out hidden ones such as the build tool's .gitignore
release_files() {
  find dist -maxdepth 1 -type f ! -name '.*' | sort
}

# Validate arguments and environment
if [[ $# -ne 1 ]]; then
  handle_error "specify the release tag"
fi

if [[ -z "${ZENODO_ACCESS_TOKEN:-}" ]]; then
  handle_error "set ZENODO_ACCESS_TOKEN"
fi

if [[ ! -f CITATION.cff ]]; then
  handle_error "run script from a directory holding CITATION.cff"
fi

if [[ -z "$(release_files 2>/dev/null)" ]]; then
  handle_error "put the release files in 'dist'"
fi

API_URL="https://zenodo.org/api/deposit/depositions"
PAUSE=5

version="${1#v}"
if [[ "$(yq '.version' CITATION.cff)" != "$version" ]]; then
  handle_error "CITATION.cff is not at version $version"
fi

# Find the latest deposition of the record
concept=$(yq '.doi' CITATION.cff | awk -F'zenodo.' '{print $2}')
latest=$(call "get latest deposition" -G -d "q=conceptrecid:$concept" "$API_URL" | jq '.[0]')
if [[ "$latest" == "null" ]]; then
  handle_error "no deposition found for the DOI in CITATION.cff"
fi

# Open a draft: a new version of a published deposition, or the one left by an earlier run
if [[ "$(echo "$latest" | jq -r '.submitted')" == "true" ]]; then
  if [[ "$(echo "$latest" | jq -r '.metadata.version')" == "$version" ]]; then
    echo "version $version is already published: $(echo "$latest" | jq -r '.links.html')"
    exit 0
  fi
  new_url=$(echo "$latest" | jq -er '.links.newversion')
  draft_url=$(call "create a new version" -X POST "$new_url" | jq -er '.links.self')
else
  draft_url=$(echo "$latest" | jq -er '.links.self')
  echo "continuing an existing draft"
fi

draft=$(call "read the draft" "$draft_url")
files_url=$(echo "$draft" | jq -er '.links.files')
publish_url=$(echo "$draft" | jq -er '.links.publish')

# Update metadata content
update=$(yq -o=json '.' CITATION.cff | jq -c '{
  title: .title,
  creators: [.authors[] | {
    name: (."family-names" + ", " + ."given-names"),
    orcid: .orcid
  }],
  description: .abstract,
  keywords: .keywords,
  version: .version,
  publication_date: ."date-released",
  license: {id: .license},
  custom: {"code:codeRepository": ."repository-code"}
}')
data=$(echo "$draft" | jq --argjson update "$update" -c '{metadata: .metadata} | .metadata += $update')
call "update metadata" -X PUT -H "Content-Type: application/json" -d "$data" "$draft_url" >/dev/null

# Replace the files carried over from the previous version
echo "$draft" | jq -r '.files[]?.links.self' | while read -r self; do
  call "delete a previous file" -X DELETE "$self" >/dev/null
done

release_files | while read -r file; do
  call "upload $(basename "$file")" -X POST -F "file=@$file" "$files_url" >/dev/null
done

# Publish only a draft that holds this version and exactly the release files
draft=$(call "read the draft" "$draft_url")
uploaded=$(echo "$draft" | jq -r '[.files[].filename] | sort | join(" ")')
expected=$(release_files | xargs -n 1 basename | sort | paste -sd " " -)

if [[ "$(echo "$draft" | jq -r '.metadata.version')" != "$version" ]]; then
  handle_error "draft is not at version $version"
fi

if [[ "$uploaded" != "$expected" ]]; then
  handle_error "draft holds '$uploaded', expected '$expected'"
fi

html_url=$(call "publish" -X POST "$publish_url" | jq -r '.links.html')
echo "published version $version: $html_url"
