terraform {
  required_version = ">= 1.11.0"
}

locals {
  name = "nested"
}

output "name" {
  value = local.name
}
