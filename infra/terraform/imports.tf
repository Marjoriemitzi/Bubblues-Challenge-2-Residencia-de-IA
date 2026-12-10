# Recursos criados no portal e trazidos para o estado do Terraform (Terraform >= 1.5).
# Os IDs usam "bubbles-rg" em minúsculas, como a API do Azure os devolve.

import {
  to = azurerm_public_ip.vm
  id = "/subscriptions/${var.subscription_id}/resourceGroups/bubbles-rg/providers/Microsoft.Network/publicIPAddresses/bubbles-vm-ip"
}

import {
  to = azurerm_network_security_rule.ssh
  id = "/subscriptions/${var.subscription_id}/resourceGroups/bubbles-rg/providers/Microsoft.Network/networkSecurityGroups/bubbles-vm-nsg/securityRules/SSH"
}
