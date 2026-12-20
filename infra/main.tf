locals {
  name           = "${var.project}-${var.environment}"
  container_name = "app"
}

module "ecr" {
  source = "./modules/ecr"

  name           = local.name
  images_to_keep = var.ecr_images_to_keep
}

module "alb" {
  source = "./modules/alb"

  name            = local.name
  vpc_id          = var.vpc_id
  subnet_ids      = var.alb_subnet_ids
  allowed_cidrs   = var.allowed_cidrs
  certificate_arn = var.certificate_arn
  container_port  = var.container_port
}

module "iam" {
  source = "./modules/iam"

  name = local.name
}

module "ecs" {
  source = "./modules/ecs"

  name               = local.name
  aws_region         = var.aws_region
  environment        = var.environment
  vpc_id             = var.vpc_id
  subnet_ids         = var.service_subnet_ids
  assign_public_ip   = var.assign_public_ip
  container_name     = local.container_name
  container_port     = var.container_port
  image              = "${module.ecr.repository_url}:${var.bootstrap_image_tag}"
  task_cpu           = var.task_cpu
  task_memory        = var.task_memory
  desired_count      = var.desired_count
  log_retention_days = var.log_retention_days
  execution_role_arn = module.iam.execution_role_arn
  task_role_arn      = module.iam.task_role_arn
  alb_security_group = module.alb.security_group_id
  target_group_arn   = module.alb.target_group_arn
}

module "monitoring" {
  source = "./modules/monitoring"

  name                    = local.name
  alb_arn_suffix          = module.alb.arn_suffix
  target_group_arn_suffix = module.alb.target_group_arn_suffix
  cluster_name            = module.ecs.cluster_name
  service_name            = module.ecs.service_name
  sns_topic_arn           = var.alarm_sns_topic_arn
}

module "github_oidc" {
  source = "./modules/github_oidc"

  name                 = local.name
  github_repository    = var.github_repository
  deploy_branch        = var.deploy_branch
  create_oidc_provider = var.create_oidc_provider
  ecr_repository_arn   = module.ecr.repository_arn
  ecs_service_arn      = module.ecs.service_arn
  passable_role_arns   = [module.iam.execution_role_arn, module.iam.task_role_arn]
}
