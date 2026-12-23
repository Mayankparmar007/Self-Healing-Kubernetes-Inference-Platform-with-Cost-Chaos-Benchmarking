terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
  # After running bootstrap, configure remote state via backend.hcl:
  # terraform init -backend-config="bucket=<YOUR_BUCKET>"
  backend "s3" {
    key            = "dev-k3s/terraform.tfstate"
    region         = "ap-south-1"
    dynamodb_table = "inferops-tf-locks"
    encrypt        = true
  }
}

provider "aws" {
  region = var.aws_region
}

variable "aws_region" {
  type    = string
  default = "ap-south-1"
}

variable "allowed_ssh_cidr" {
  type        = string
  description = "Your public IP/32 for SSH and kubectl"
}

variable "ssh_public_key" {
  type        = string
  description = "SSH public key for k3s EC2 instance"
  default     = ""
}

module "vpc" {
  source = "../../modules/vpc"
  name   = "inferops-dev"
}

module "ecr" {
  source          = "../../modules/ecr"
  repository_name = "inferops-gateway"
}

module "k3s" {
  source           = "../../modules/k3s-spot"
  name             = "inferops-dev"
  vpc_id           = module.vpc.vpc_id
  subnet_ids       = module.vpc.public_subnet_ids
  instance_type    = "t3.micro"
  use_spot         = false
  allowed_ssh_cidr = var.allowed_ssh_cidr
  ssh_public_key   = var.ssh_public_key
}

output "ecr_repository_url" {
  value = module.ecr.repository_url
}

output "k3s_server_public_ip" {
  value = module.k3s.k3s_server_public_ip
}
