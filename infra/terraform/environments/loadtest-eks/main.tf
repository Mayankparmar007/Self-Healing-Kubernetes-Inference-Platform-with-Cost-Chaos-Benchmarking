terraform {
  required_version = ">= 1.6.0"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
  backend "s3" {
    key            = "loadtest-eks/terraform.tfstate"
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

module "vpc" {
  source = "../../modules/vpc"
  name   = "inferops-loadtest"
}

module "ecr" {
  source          = "../../modules/ecr"
  repository_name = "inferops-gateway"
}

module "eks" {
  source       = "../../modules/eks"
  cluster_name = "inferops-loadtest"
  vpc_id       = module.vpc.vpc_id
  subnet_ids   = module.vpc.public_subnet_ids
}

output "eks_cluster_name" {
  value = module.eks.cluster_name
}

output "eks_cluster_endpoint" {
  value = module.eks.cluster_endpoint
}

output "ecr_repository_url" {
  value = module.ecr.repository_url
}
