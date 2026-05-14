#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
SOURCE_DEF_FILE="${LLAMA_CONTAINER_DEF:-/projects/F202500010HPCVLABUMINHO/guide4/container/container-llama-openblas.def}"
LOCAL_DEF_FILE="${ROOT_DIR}/containers/container-llama-openblas.def"
OUT_IMAGE="${LLAMA_CONTAINER_IMAGE:-${ROOT_DIR}/containers/llama-openblas.sif}"

mkdir -p "${ROOT_DIR}/containers" "${ROOT_DIR}/logs"

if command -v apptainer >/dev/null 2>&1; then
  CONTAINER_RUNTIME="apptainer"
elif command -v singularity >/dev/null 2>&1; then
  CONTAINER_RUNTIME="singularity"
else
  echo "Neither apptainer nor singularity was found."
  exit 1
fi

if [[ ! -f "${SOURCE_DEF_FILE}" ]]; then
  echo "Container definition not found: ${SOURCE_DEF_FILE}"
  exit 1
fi

cp "${SOURCE_DEF_FILE}" "${LOCAL_DEF_FILE}"

echo "Source definition: ${SOURCE_DEF_FILE}"
echo "Local definition: ${LOCAL_DEF_FILE}"
echo "Output image: ${OUT_IMAGE}"
"${CONTAINER_RUNTIME}" --version | tee "${ROOT_DIR}/logs/container_runtime_version.txt"

"${CONTAINER_RUNTIME}" build ${CONTAINER_BUILD_OPTS:-} "${OUT_IMAGE}" "${LOCAL_DEF_FILE}"

echo "Container image created: ${OUT_IMAGE}"
