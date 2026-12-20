output "service_url" {
  description = "Base URL of the service behind the load balancer."
  value       = "${var.certificate_arn == null ? "http" : "https"}://${module.alb.dns_name}"
}

output "ecr_repository_url" {
  description = "Registry URL of the image repository."
  value       = module.ecr.repository_url
}

output "log_group_name" {
  description = "CloudWatch log group with the container logs."
  value       = module.ecs.log_group_name
}

output "github_actions_variables" {
  description = "Values to set as GitHub Actions repository variables. The deploy workflow reads them."
  value = {
    AWS_REGION     = var.aws_region
    AWS_ROLE_ARN   = module.github_oidc.role_arn
    ECR_REPOSITORY = module.ecr.repository_name
    ECS_CLUSTER    = module.ecs.cluster_name
    ECS_SERVICE    = module.ecs.service_name
    TASK_FAMILY    = module.ecs.task_family
    CONTAINER_NAME = local.container_name
    SERVICE_URL    = "${var.certificate_arn == null ? "http" : "https"}://${module.alb.dns_name}"
  }
}
