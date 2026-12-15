#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
MANIFESTS_DIR="${ROOT_DIR}/manifests"

usage() {
  cat <<EOF
Uso: $(basename "$0") <apply|delete> [kube-news|fake-shop|all]

Exemplos:
  $(basename "$0") apply            # aplica kube-news e fake-shop
  $(basename "$0") apply kube-news  # aplica apenas kube-news
  $(basename "$0") delete           # remove kube-news e fake-shop
  $(basename "$0") delete fake-shop # remove apenas fake-shop
EOF
  exit 1
}

if [[ $# -lt 1 ]]; then
  usage
fi

ACTION="$1"
TARGET="${2:-all}"

case "$ACTION" in
  apply|delete) ;;
  *) usage ;;
esac

case "$TARGET" in
  all)       APPS=("kube-news" "fake-shop") ;;
  kube-news) APPS=("kube-news") ;;
  fake-shop) APPS=("fake-shop") ;;
  *)         usage ;;
esac

for app in "${APPS[@]}"; do
  ns="${app}-dev"
  dir="${MANIFESTS_DIR}/${app}"

  if [[ "$ACTION" == "apply" ]]; then
    echo "==> Garantindo namespace ${ns}..."
    kubectl create namespace "${ns}" --dry-run=client -o yaml | kubectl apply -f -
    echo "==> Aplicando manifests de ${app} em ${ns}..."
    kubectl apply -f "${dir}/"
  else
    echo "==> Removendo manifests de ${app} em ${ns}..."
    kubectl delete -f "${dir}/" --ignore-not-found=true
    echo "==> Removendo namespace ${ns}..."
    kubectl delete namespace "${ns}" --ignore-not-found=true
  fi
done

echo "==> Concluído (${ACTION} / ${TARGET})."
