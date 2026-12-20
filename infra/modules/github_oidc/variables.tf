variable "name" {
  description = "Prefix for the role name."
  type        = string
}

variable "github_repository" {
  description = "GitHub repository allowed to assume the role, as owner/name."
  type        = string
}

variable "deploy_branch" {
  description = "Branch whose workflow runs may assume the role."
  type        = string
}

variable "create_oidc_provider" {
  description = "Create the GitHub OIDC identity provider, or look up the existing one."
  type        = bool
}

variable "ecr_repository_arn" {
  description = "Repository the role may push images to."
  type        = string
}

variable "ecs_service_arn" {
  description = "Service the role may update."
  type        = string
}

variable "passable_role_arns" {
  description = "Task and execution roles the role may pass to ECS when it registers a task definition."
  type        = list(string)
}
