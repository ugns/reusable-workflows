terraform {
  required_version = ">= 1.11.0"
}

variable "name" {
  type    = string
  default = "offline"
}

output "name" {
  value = var.name
}
