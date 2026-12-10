terraform {
  required_version = ">= 1.6"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 4.0"
    }
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }

  # Estado remoto compartilhado pelo time (criado por bootstrap.sh).
  # Os valores vêm de backend.hcl:  terraform init -backend-config=backend.hcl
  backend "azurerm" {
    container_name = "tfstate"
    key            = "bubbles/prod.tfstate"
  }
}

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
}
