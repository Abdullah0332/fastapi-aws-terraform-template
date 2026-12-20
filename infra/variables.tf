variable "aws_region" {
  description = "AWS region for all resources."
  type        = string
  default     = "eu-central-1"
}

variable "project" {
  description = "Short project name. Used as a prefix for resource names."
  type        = string
  default     = "fastapi-template"

  validation {
    condition     = can(regex("^[a-z][a-z0-9-]{1,20}$", var.project))
    error_message = "project must be 2 to 21 characters: lowercase letters, digits and hyphens, starting with a letter."
  }
}

variable "environment" {
  description = "Deployment environment, for example staging or production."
  type        = string
  default     = "production"

  validation {
    condition     = can(regex("^[a-z][a-z0-9]{1,9}$", var.environment))
    error_message = "environment must be 2 to 10 lowercase letters or digits, starting with a letter."
  }
}

variable "vpc_id" {
  description = "ID of the VPC to deploy into."
  type        = string
}

variable "alb_subnet_ids" {
  description = "Public subnets for the load balancer, in at least two availability zones."
  type        = list(string)

  validation {
    condition     = length(var.alb_subnet_ids) >= 2
    error_message = "An application load balancer needs subnets in at least two availability zones."
  }
}

variable "service_subnet_ids" {
  description = "Subnets for the Fargate tasks."
  type        = list(string)
}

variable "assign_public_ip" {
  description = "Give tasks a public IP. Needed in public subnets, where there is no NAT gateway, so that tasks can reach ECR and CloudWatch. Set to false for private subnets with NAT or VPC endpoints."
  type        = bool
  default     = true
}

variable "allowed_cidrs" {
  description = "CIDR blocks allowed to reach the load balancer."
  type        = list(string)
  default     = ["0.0.0.0/0"]
}

variable "certificate_arn" {
  description = "ACM certificate ARN. When set, the load balancer serves HTTPS on 443 and redirects port 80 to it. When null, it serves plain HTTP on 80."
  type        = string
  default     = null
}

variable "container_port" {
  description = "Port the container listens on."
  type        = number
  default     = 8000
}

variable "task_cpu" {
  description = "Fargate task CPU units (256 = 0.25 vCPU)."
  type        = number
  default     = 256
}

variable "task_memory" {
  description = "Fargate task memory in MiB."
  type        = number
  default     = 512
}

variable "desired_count" {
  description = "Number of tasks to keep running."
  type        = number
  default     = 2
}

variable "bootstrap_image_tag" {
  description = "Image tag written into the first task definition revision. The deploy pipeline registers every later revision with the commit SHA as tag, so this value only matters until the first deploy."
  type        = string
  default     = "bootstrap"
}

variable "log_retention_days" {
  description = "Days to keep container logs in CloudWatch."
  type        = number
  default     = 30
}

variable "ecr_images_to_keep" {
  description = "Number of images the ECR lifecycle policy keeps. Older ones are deleted."
  type        = number
  default     = 20
}

variable "alarm_sns_topic_arn" {
  description = "SNS topic that receives alarm and OK notifications. When null, the alarms exist but notify nobody."
  type        = string
  default     = null
}

variable "github_repository" {
  description = "GitHub repository allowed to deploy, as owner/name."
  type        = string

  validation {
    condition     = can(regex("^[^/\\s]+/[^/\\s]+$", var.github_repository))
    error_message = "github_repository must look like owner/name."
  }
}

variable "deploy_branch" {
  description = "Branch whose workflow runs may assume the deploy role."
  type        = string
  default     = "main"
}

variable "create_oidc_provider" {
  description = "Create the GitHub OIDC identity provider. An AWS account can hold only one per URL, so set this to false if the account already has it."
  type        = bool
  default     = true
}
