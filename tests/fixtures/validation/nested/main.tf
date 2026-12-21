terraform {
  required_version = ">= 1.17.3"
}

locals {
  name = "nested"
}

output "name" {
  value = local.name
}
