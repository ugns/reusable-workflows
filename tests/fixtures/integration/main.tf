terraform {
  required_version = ">= 1.4.0"
}

resource "terraform_data" "integration" {
  input = "integration-test"
}
