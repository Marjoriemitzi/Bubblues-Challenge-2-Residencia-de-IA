#!/usr/bin/env bash
# Cria (uma vez) a Storage Account do estado remoto do Terraform e gera backend.hcl.
# Idempotente: se já existir, apenas regrava backend.hcl.
set -euo pipefail
cd "$(dirname "$0")"

RG="${RG:-bubbles-rg}"
LOCATION="${LOCATION:-northcentralus}"
SUB_ID="$(az account show --query id -o tsv)"
# Nome global e determinístico (3-24 chars, minúsculas/números)
SA="${TFSTATE_ACCOUNT:-bubblestf$(echo -n "$SUB_ID" | sha256sum | cut -c1-10)}"

if ! az storage account show -g "$RG" -n "$SA" >/dev/null 2>&1; then
  echo "Criando storage account $SA em $RG..."
  az storage account create -g "$RG" -n "$SA" -l "$LOCATION" \
    --sku Standard_LRS --kind StorageV2 --min-tls-version TLS1_2 \
    --allow-blob-public-access false -o none
fi
az storage container create --name tfstate --account-name "$SA" --auth-mode login -o none 2>/dev/null \
  || az storage container create --name tfstate --account-name "$SA" -o none

cat > backend.hcl <<EOT
resource_group_name  = "$RG"
storage_account_name = "$SA"
EOT
echo "backend.hcl gerado (storage account: $SA). Próximo passo: terraform init -backend-config=backend.hcl"
