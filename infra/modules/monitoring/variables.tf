variable "name" {
  description = "Prefix for alarm names."
  type        = string
}

variable "alb_arn_suffix" {
  description = "Load balancer ARN suffix (CloudWatch dimension)."
  type        = string
}

variable "target_group_arn_suffix" {
  description = "Target group ARN suffix (CloudWatch dimension)."
  type        = string
}

variable "cluster_name" {
  description = "ECS cluster name (CloudWatch dimension)."
  type        = string
}

variable "service_name" {
  description = "ECS service name (CloudWatch dimension)."
  type        = string
}

variable "sns_topic_arn" {
  description = "SNS topic for alarm and OK notifications, or null for none."
  type        = string
}

variable "target_5xx_threshold" {
  description = "Number of 5xx responses from the app in five minutes that raises the alarm."
  type        = number
  default     = 10
}

variable "p95_latency_threshold_seconds" {
  description = "p95 response time of the app, in seconds, that raises the alarm."
  type        = number
  default     = 1
}

variable "utilization_threshold_percent" {
  description = "Average CPU or memory use of the service, in percent, that raises the alarm."
  type        = number
  default     = 80
}
