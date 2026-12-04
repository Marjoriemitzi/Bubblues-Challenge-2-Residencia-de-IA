# Atalhos de teste e deploy. Veja DEPLOY.md (seção "Deploy na Azure").
COMPOSE_E2E = docker compose -p bubbles-e2e -f docker-compose.yml -f docker-compose.e2e.yml
TF = cd infra/terraform && terraform
# Usa ~/.ansible/bubbles-vault-pass se existir; senão, pede a senha do vault
VAULT_PASS_FILE ?= $(HOME)/.ansible/bubbles-vault-pass
VAULT_OPT = $(if $(wildcard $(VAULT_PASS_FILE)),--vault-password-file $(VAULT_PASS_FILE),--ask-vault-pass)
ANSIBLE = cd infra/ansible && ansible-playbook $(VAULT_OPT)
FQDN ?= bubbles-api.northcentralus.cloudapp.azure.com
# SSH temporário (redes compartilhadas, ex.: faculdade): regra fora do Terraform, só com o IP atual
AZ_RG ?= bubbles-rg
AZ_NSG ?= bubbles-vm-nsg
SSH_TEMP_RULE ?= ssh-temporario

.PHONY: e2e-up e2e-seed e2e e2e-down infra deploy seed smoke publish-mobile ssh-open ssh-close

e2e-up:          ## Sobe Postgres + API para os testes E2E
	$(COMPOSE_E2E) up -d --build --wait postgres api

e2e-seed:        ## Catálogo fictício [E2E] + embeddings
	./tests/e2e/seed.sh

e2e: e2e-up e2e-seed  ## Todos os E2E (backend, mobile, web)
	./tests/e2e/run_backend.sh
	./tests/e2e/run_playwright.sh mobile
	./tests/e2e/run_playwright.sh frontend

e2e-down:
	$(COMPOSE_E2E) down -v

infra:           ## Terraform: DNS, NSG e inventário do Ansible
	cd infra/terraform && ./bootstrap.sh
	$(TF) init -backend-config=backend.hcl && terraform apply

deploy:          ## Ansible: provisiona a VM e publica postgres + api + caddy
	$(ANSIBLE) site.yml

seed:            ## Envia o catálogo local (scripts/dump_catalogo.sh) para a VM
	./scripts/dump_catalogo.sh
	$(ANSIBLE) seed.yml

smoke:           ## Smoke E2E contra produção
	E2E_BASE_URL=https://$(FQDN) E2E_ORIGIN=https://$(FQDN) ./tests/e2e/run_backend.sh -m smoke

publish-mobile:  ## Publica o app no canal production (Expo Go)
	cd mobile && npm run update:prod

ssh-open:        ## Libera SSH só para o IP público atual (use em rede compartilhada; feche com ssh-close)
	@IP=$$(curl -fsS https://api.ipify.org) && \
	az network nsg rule create -g $(AZ_RG) --nsg-name $(AZ_NSG) -n $(SSH_TEMP_RULE) \
	  --priority 305 --direction Inbound --access Allow --protocol Tcp \
	  --source-address-prefixes $$IP/32 --destination-port-ranges 22 \
	  --description "SSH temporario (make ssh-open)" -o none && \
	echo "SSH liberado para $$IP. Ao terminar: make ssh-close"

ssh-close:       ## Remove a liberação temporária de SSH
	@az network nsg rule delete -g $(AZ_RG) --nsg-name $(AZ_NSG) -n $(SSH_TEMP_RULE) -o none && \
	echo "Regra temporária de SSH removida."
