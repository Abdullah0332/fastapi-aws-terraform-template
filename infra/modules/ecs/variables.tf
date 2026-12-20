variable "name" {
  description = "Prefix for resource names. Also the cluster, service and task family name."
  type        = string
}

variable "aws_region" {
  description = "Region of the CloudWatch log group."
  type        = string
}

variable "environment" {
  description = "Passed to the container as APP_ENV."
  type        = string
}

variable "vpc_id" {
  description = "VPC of the tasks."
  type        = string
}

variable "subnet_ids" {
  description = "Subnets of the tasks."
  type        = list(string)
}

variable "assign_public_ip" {
  description = "Give tasks a public IP."
  type        = bool
}

variable "container_name" {
  description = "Name of the container in the task definition."
  type        = string
}

variable "container_port" {
  description = "Port the container listens on."
  type        = number
}

variable "image" {
  description = "Image reference for the first task definition revision."
  type        = string
}

variable "task_cpu" {
  description = "Task CPU units."
  type        = number
}

variable "task_memory" {
  description = "Task memory in MiB."
  type        = number
}

variable "desired_count" {
  description = "Number of tasks to keep running."
  type        = number
}

variable "log_retention_days" {
  description = "Days to keep container logs."
  type        = number
}

variable "execution_role_arn" {
  description = "Role ECS uses to pull the image and write logs."
  type        = string
}

variable "task_role_arn" {
  description = "Role the application runs as."
  type        = string
}

variable "alb_security_group" {
  description = "Security group of the load balancer. The only allowed source of inbound traffic."
  type        = string
}

variable "target_group_arn" {
  description = "Target group the tasks register in."
  type        = string
}
