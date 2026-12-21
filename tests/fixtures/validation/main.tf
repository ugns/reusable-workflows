terraform {
  required_version = ">= 1.17.3"
}

variable "name" {
  type    = string
  default = "offline"
}

output "name" {
  value = var.name
}
