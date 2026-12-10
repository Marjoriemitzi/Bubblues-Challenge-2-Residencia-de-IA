output "fqdn" {
  description = "Domínio público da API/web (HTTPS via Caddy)."
  value       = local.fqdn
}

output "public_ip" {
  value = azurerm_public_ip.vm.ip_address
}

output "api_base_url" {
  description = "Valor de EXPO_PUBLIC_API_BASE_URL para o app."
  value       = "https://${local.fqdn}/api"
}

output "vm_id" {
  value = data.azurerm_virtual_machine.vm.id
}
