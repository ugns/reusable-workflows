terraform {
  required_version = ">= 1.17.3"
  required_providers {
    random = {
      source  = "hashicorp/random"
      version = "3.9.0"
    }
  }
}

resource "random_pet" "fixture" {
  length = 2
}
