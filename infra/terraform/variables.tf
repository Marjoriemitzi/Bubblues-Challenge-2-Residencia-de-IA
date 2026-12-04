variable "subscription_id" {
  description = "ID da assinatura Azure (az account show --query id -o tsv)."
  type        = string
}

variable "resource_group_name" {
  description = "Resource Group onde a VM já existe."
  type        = string
  default     = "bubbles-rg"
}

variable "vm_name" {
  description = "Nome da VM existente (criada manualmente no portal; NÃO é gerenciada pelo Terraform)."
  type        = string
  default     = "bubbles-vm"
}

variable "nsg_name" {
  type    = string
  default = "bubbles-vm-nsg"
}

variable "public_ip_name" {
  type    = string
  default = "bubbles-vm-ip"
}

variable "dns_label" {
  description = "Rótulo DNS → <label>.<região>.cloudapp.azure.com (usado pelo HTTPS do Caddy)."
  type        = string
  default     = "bubbles-api"
}

variable "admin_cidrs" {
  description = "CIDRs autorizados a acessar SSH (ex.: [\"177.202.159.20/32\"]). Nunca use 0.0.0.0/0."
  type        = list(string)

  validation {
    condition     = length(var.admin_cidrs) > 0 && !contains(var.admin_cidrs, "0.0.0.0/0") && !contains(var.admin_cidrs, "*")
    error_message = "Informe ao menos um CIDR específico; SSH aberto para a internet não é permitido."
  }
}

variable "ssh_user" {
  description = "Usuário administrador da VM (usado no inventário do Ansible)."
  type        = string
  default     = "yan"
}

variable "ssh_private_key_file" {
  description = "Chave privada SSH usada pelo Ansible."
  type        = string
  default     = "~/.ssh/bubbles-vm.pem"
}
