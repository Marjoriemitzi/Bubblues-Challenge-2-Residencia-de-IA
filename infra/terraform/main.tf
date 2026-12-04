# Infra Azure do Bubbles. Estratégia de baixo risco:
#  - VM, NIC, disco e VNet existentes são lidos como data sources (nunca recriados).
#  - Apenas o IP público (rótulo DNS) e as regras da NSG são gerenciados.

locals {
  # O provider só preenche `fqdn` depois do apply; o nome é determinístico, então o derivamos
  # para que o inventário do Ansible e os outputs já saiam corretos no primeiro apply.
  fqdn = "${var.dns_label}.${data.azurerm_resource_group.rg.location}.cloudapp.azure.com"
}

data "azurerm_resource_group" "rg" {
  name = var.resource_group_name
}

data "azurerm_virtual_machine" "vm" {
  name                = var.vm_name
  resource_group_name = data.azurerm_resource_group.rg.name
}

data "azurerm_network_security_group" "nsg" {
  name                = var.nsg_name
  resource_group_name = data.azurerm_resource_group.rg.name
}

# IP público já existente (importado em imports.tf): ganha o rótulo DNS para o HTTPS.
resource "azurerm_public_ip" "vm" {
  name                    = var.public_ip_name
  resource_group_name     = data.azurerm_resource_group.rg.name
  location                = data.azurerm_resource_group.rg.location
  allocation_method       = "Static"
  sku                     = "Standard"
  ip_version              = "IPv4"
  idle_timeout_in_minutes = 4
  domain_name_label       = var.dns_label

  tags = {
    project    = "bubbles"
    managed-by = "terraform"
  }

  lifecycle {
    prevent_destroy = true
  }
}

# Regra SSH existente (importada): restringe a origem aos IPs da equipe.
resource "azurerm_network_security_rule" "ssh" {
  name                        = "SSH"
  priority                    = 300
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "Tcp"
  source_port_range           = "*"
  destination_port_range      = "22"
  source_address_prefixes     = var.admin_cidrs
  destination_address_prefix  = "*"
  resource_group_name         = data.azurerm_resource_group.rg.name
  network_security_group_name = data.azurerm_network_security_group.nsg.name
  description                 = "SSH apenas para a equipe (gerenciado por Terraform)"
}

# HTTP (desafio ACME + redirect) e HTTPS (Caddy) abertos para a internet.
resource "azurerm_network_security_rule" "web" {
  name                        = "HTTP-HTTPS"
  priority                    = 310
  direction                   = "Inbound"
  access                      = "Allow"
  protocol                    = "*" # TCP 80/443 + UDP 443 (HTTP/3)
  source_port_range           = "*"
  destination_port_ranges     = ["80", "443"]
  source_address_prefix       = "Internet"
  destination_address_prefix  = "*"
  resource_group_name         = data.azurerm_resource_group.rg.name
  network_security_group_name = data.azurerm_network_security_group.nsg.name
  description                 = "Caddy: API + web (gerenciado por Terraform)"
}

# Inventário do Ansible gerado a partir dos outputs.
resource "local_file" "ansible_inventory" {
  filename        = "${path.module}/../ansible/inventory.ini"
  file_permission = "0644"
  content         = <<-EOT
    # Gerado pelo Terraform (infra/terraform). Não edite à mão.
    [bubbles]
    ${local.fqdn} ansible_host=${azurerm_public_ip.vm.ip_address} ansible_user=${var.ssh_user} ansible_ssh_private_key_file=${var.ssh_private_key_file}

    [bubbles:vars]
    bubbles_domain=${local.fqdn}
  EOT
}
