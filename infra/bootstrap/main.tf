# One-time setup, run locally with your own AWS credentials:
#   - S3 bucket for Terraform state
#   - GitHub OIDC provider and a deploy role (no long-lived AWS keys in GitHub)

terraform {
  required_version = ">= 1.6"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
  }
}

variable "region" {
  type    = string
  default = "eu-central-1"
}

variable "github_repo" {
  type        = string
  description = "GitHub repository as OWNER/REPO, e.g. akosgrama/recon-tool"
}

variable "github_repo_id" {
  type        = string
  default     = ""
  description = <<-EOT
    Optional. Some GitHub accounts send an ID-based OIDC subject, e.g.
    "repo:cyberakos@47077510/recon-tool@1498377421:environment:production".
    Set this to the part after "repo:" and before the next colon, e.g.
    "cyberakos@47077510/recon-tool@1498377421".
  EOT
}

provider "aws" {
  region = var.region
}

data "aws_caller_identity" "current" {}

resource "aws_s3_bucket" "tfstate" {
  bucket = "recon-tfstate-${data.aws_caller_identity.current.account_id}"
}

resource "aws_s3_bucket_versioning" "tfstate" {
  bucket = aws_s3_bucket.tfstate.id
  versioning_configuration {
    status = "Enabled"
  }
}

resource "aws_s3_bucket_server_side_encryption_configuration" "tfstate" {
  bucket = aws_s3_bucket.tfstate.id
  rule {
    apply_server_side_encryption_by_default {
      sse_algorithm = "AES256"
    }
  }
}

resource "aws_s3_bucket_public_access_block" "tfstate" {
  bucket                  = aws_s3_bucket.tfstate.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}

resource "aws_iam_openid_connect_provider" "github" {
  url             = "https://token.actions.githubusercontent.com"
  client_id_list  = ["sts.amazonaws.com"]
  thumbprint_list = ["6938fd4d98bab03faadb97b34396831e3780aea1"]
}

data "aws_iam_policy_document" "trust" {
  statement {
    actions = ["sts:AssumeRoleWithWebIdentity"]
    principals {
      type        = "Federated"
      identifiers = [aws_iam_openid_connect_provider.github.arn]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:aud"
      values   = ["sts.amazonaws.com"]
    }
    condition {
      test     = "StringEquals"
      variable = "token.actions.githubusercontent.com:sub"
      # A job that uses `environment: production` gets an environment-based subject,
      # not a branch-based one, so both are allowed.
      values = compact([
        "repo:${var.github_repo}:environment:production",
        "repo:${var.github_repo}:ref:refs/heads/main",
        var.github_repo_id == "" ? "" : "repo:${var.github_repo_id}:environment:production",
        var.github_repo_id == "" ? "" : "repo:${var.github_repo_id}:ref:refs/heads/main",
      ])
    }
  }
}

resource "aws_iam_role" "deploy" {
  name               = "recon-github-deploy"
  assume_role_policy = data.aws_iam_policy_document.trust.json
}

# Demo shortcut: broad rights so Terraform can create IAM roles, Lambda, API Gateway, ECR, S3.
# For anything real, replace with a least-privilege policy.
resource "aws_iam_role_policy_attachment" "deploy_admin" {
  role       = aws_iam_role.deploy.name
  policy_arn = "arn:aws:iam::aws:policy/AdministratorAccess"
}

output "state_bucket" {
  value = aws_s3_bucket.tfstate.bucket
}

output "deploy_role_arn" {
  value = aws_iam_role.deploy.arn
}